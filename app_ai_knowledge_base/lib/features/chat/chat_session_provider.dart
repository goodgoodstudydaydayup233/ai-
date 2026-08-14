import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../core/network/sse_client.dart';
import '../../../data/models/ai/chat_config.dart';
import '../../../data/models/ai/chat_event.dart';
import '../../../data/models/ai/chat_session.dart';
import '../../../data/models/ai/model_config.dart';
import '../../../data/repositories/ai/chat_config_repository.dart';
import '../../../data/repositories/ai/chat_session_repository.dart';
import '../../../data/repositories/ai/model_config_repository.dart';

/// 单条对话消息
class ChatMessage {
  final String role; // user / assistant
  final String content;
  final bool streaming;

  /// 处理阶段状态（如"正在检索知识库…"）
  final List<String> statuses;

  /// 思考内容（show_thinking 且为 reasoning 模型）
  final String thinking;
  final List<ChatSource> sources;
  final List<ChatReference> references;
  final List<ChatWebError> webErrors;
  final String? error;

  const ChatMessage({
    required this.role,
    this.content = '',
    this.streaming = false,
    this.statuses = const [],
    this.thinking = '',
    this.sources = const [],
    this.references = const [],
    this.webErrors = const [],
    this.error,
  });

  ChatMessage copyWith({
    String? content,
    bool? streaming,
    List<String>? statuses,
    String? thinking,
    List<ChatSource>? sources,
    List<ChatReference>? references,
    List<ChatWebError>? webErrors,
    String? error,
  }) =>
      ChatMessage(
        role: role,
        content: content ?? this.content,
        streaming: streaming ?? this.streaming,
        statuses: statuses ?? this.statuses,
        thinking: thinking ?? this.thinking,
        sources: sources ?? this.sources,
        references: references ?? this.references,
        webErrors: webErrors ?? this.webErrors,
        error: error ?? this.error,
      );
}

/// 对话会话状态
class ChatSessionState {
  /// 当前会话 ID（null 表示尚未落库，发送首条消息时自动新建）
  final int? sessionId;

  /// 初始化加载中
  final bool loading;
  final ChatConfigData? chatConfig;

  /// 可切换的 AI 配置列表（顶部配置切换器数据源）
  final List<ChatConfigData> configs;

  /// 可用模型配置
  final List<ModelConfigData> models;
  final ModelConfigData? selectedModel;

  /// 流式对话中
  final bool busy;
  final List<ChatMessage> messages;
  final String? error;

  const ChatSessionState({
    this.sessionId,
    this.loading = false,
    this.chatConfig,
    this.configs = const [],
    this.models = const [],
    this.selectedModel,
    this.busy = false,
    this.messages = const [],
    this.error,
  });

  bool get ready => chatConfig != null && selectedModel != null;

  ChatSessionState copyWith({
    int? sessionId,
    bool clearSessionId = false,
    bool? loading,
    ChatConfigData? chatConfig,
    List<ChatConfigData>? configs,
    List<ModelConfigData>? models,
    ModelConfigData? selectedModel,
    bool? busy,
    List<ChatMessage>? messages,
    String? error,
  }) =>
      ChatSessionState(
        sessionId: clearSessionId ? null : (sessionId ?? this.sessionId),
        loading: loading ?? this.loading,
        chatConfig: chatConfig ?? this.chatConfig,
        configs: configs ?? this.configs,
        models: models ?? this.models,
        selectedModel: selectedModel ?? this.selectedModel,
        busy: busy ?? this.busy,
        messages: messages ?? this.messages,
        error: error ?? this.error,
      );
}

/// 对话会话控制器（页面关闭即销毁）
final chatSessionProvider =
    NotifierProvider<ChatSessionNotifier, ChatSessionState>(ChatSessionNotifier.new);

class ChatSessionNotifier extends Notifier<ChatSessionState> {
  CancelToken? _cancelToken;
  bool _stopped = false;

  @override
  ChatSessionState build() {
    ref.onDispose(() => _cancelToken?.cancel());
    return const ChatSessionState();
  }

  /// 加载会话页所需数据
  ///
  /// - 会话模式（sessionId 非空）：加载会话详情（消息历史）并回填其配置/模型
  /// - 新对话模式（sessionId 为空）：按 configId/modelId 或默认配置初始化
  Future<void> init({int? sessionId, int configId = 0, int modelId = 0}) async {
    // 每次进入会话重置状态：清空消息/忙碌/错误，避免切换对话后残留上次的对话记录
    _cancelToken?.cancel();
    _stopped = false;
    state = const ChatSessionState(loading: true);
    try {
      // 顶部配置切换器数据源：当前用户可用的 AI 配置
      final configsFuture = ChatConfigRepository.list(page: 1, pageSize: 100);
      // 对话场景只需"可用"模型：本人 user-level + shared，避免管理员选中他人模型导致对话报"模型配置不存在或未启用"
      final modelsFuture = ModelConfigRepository.list(page: 1, pageSize: 100, usableOnly: true);

      if (sessionId != null) {
        // ===== 会话模式：加载历史消息 + 会话关联的配置/模型 =====
        final detailFuture = ChatSessionRepository.detail(sessionId);
        final configs = await configsFuture;
        final models = await modelsFuture;
        final detail = await detailFuture;
        ChatConfigData? config;
        if (detail.chatConfigId != null) {
          for (final c in configs.list) {
            if (c.id == detail.chatConfigId) {
              config = c;
              break;
            }
          }
        }
        config ??= _defaultConfig(configs.list);
        state = state.copyWith(
          loading: false,
          sessionId: detail.id,
          chatConfig: config,
          configs: configs.list,
          models: models.list,
          selectedModel: _selectModel(models.list, detail.modelConfigId),
          messages: _fromHistory(detail.messages),
        );
      } else {
        // ===== 新对话模式 =====
        final configs = await configsFuture;
        final models = await modelsFuture;
        ChatConfigData? config;
        if (configId != 0) {
          for (final c in configs.list) {
            if (c.id == configId) {
              config = c;
              break;
            }
          }
        }
        config ??= _defaultConfig(configs.list);
        state = state.copyWith(
          loading: false,
          chatConfig: config,
          configs: configs.list,
          models: models.list,
          selectedModel: _selectModel(models.list, modelId),
        );
      }
    } on ApiException catch (e) {
      state = state.copyWith(loading: false, error: e.message);
    }
  }

  /// 默认 AI 配置：默认项优先，否则取第一个启用项
  ChatConfigData? _defaultConfig(List<ChatConfigData> configs) {
    if (configs.isEmpty) return null;
    for (final c in configs) {
      if (c.status == '0' && c.isDefault) return c;
    }
    for (final c in configs) {
      if (c.status == '0') return c;
    }
    return configs.first;
  }

  /// 按指定 ID 或默认项选中模型
  ModelConfigData? _selectModel(List<ModelConfigData> models, int? id) {
    if (id != null && id != 0) {
      for (final m in models) {
        if (m.id == id) return m;
      }
    }
    for (final m in models) {
      if (m.isDefault) return m;
    }
    return models.isEmpty ? null : models.first;
  }

  /// 会话消息历史 → 对话消息（meta 还原思考/引用/来源/联网失败）
  List<ChatMessage> _fromHistory(List<ChatMessageData> msgs) {
    return msgs.map((m) {
      final meta = m.meta ?? const <String, dynamic>{};
      return ChatMessage(
        role: m.role,
        content: m.content,
        thinking: meta['thinking'] as String? ?? '',
        references: (meta['references'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(ChatReference.fromJson)
                .toList() ??
            const [],
        sources: (meta['sources'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(ChatSource.fromJson)
                .toList() ??
            const [],
        webErrors: (meta['web_errors'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(ChatWebError.fromJson)
                .toList() ??
            const [],
      );
    }).toList();
  }

  /// 在当前页开启新对话：重置会话（sessionId 置空 + 清空消息），首条消息发送时自动落库
  void startNewChat() {
    _cancelToken?.cancel();
    _stopped = false;
    state = state.copyWith(clearSessionId: true, messages: const [], busy: false);
  }

  /// 切换 AI 配置：中断当前回复并重新加载配置（保留当前会话与历史消息，不影响已有对话内容）
  Future<void> changeConfig(int configId) async {
    if (configId == state.chatConfig?.id) return;
    // 流式回复中切换配置：先主动停止当前回复（半截内容保留，不标错），再加载新配置
    if (state.busy) stop();
    state = state.copyWith(loading: true);
    try {
      final config = await ChatConfigRepository.detail(configId);
      state = state.copyWith(
        loading: false,
        chatConfig: config,
        // 仅更新配置：保留 sessionId 与 messages，切换配置不应对会话内容产生影响
      );
    } on ApiException catch (e) {
      state = state.copyWith(loading: false, error: e.message);
    }
  }

  /// 切换模型
  void changeModel(int id) {
    for (final m in state.models) {
      if (m.id == id) {
        state = state.copyWith(selectedModel: m);
        return;
      }
    }
  }

  /// 发送消息（会话模式落库：无会话时先自动新建；追加用户消息 + 空的流式助手消息）
  Future<void> sendMessage(String text) async {
    final current = state;
    if (current.busy || !current.ready) return;
    final trimmed = text.trim();
    if (trimmed.isEmpty) return;

    // 会话模式：当前会话未落库时先新建（携带当前配置/模型），之后消息写入该会话
    if (current.sessionId == null) {
      try {
        final session = await ChatSessionRepository.create(
          chatConfigId: current.chatConfig?.id,
          modelConfigId: current.selectedModel?.id,
        );
        state = state.copyWith(sessionId: session.id);
      } on ApiException catch (e) {
        state = state.copyWith(error: '新建会话失败，无法保存对话记录：${e.message}');
        return;
      }
    }

    final userMessage = ChatMessage(role: 'user', content: trimmed);
    final assistantMessage = const ChatMessage(role: 'assistant', streaming: true);
    state = state.copyWith(
      busy: true,
      messages: [...current.messages, userMessage, assistantMessage],
    );
    final messageIndex = state.messages.length - 1;

    final history = state.messages
        .where((m) => !m.streaming)
        .map((m) => {'role': m.role, 'content': m.content})
        .toList();

    _stopped = false;
    _cancelToken = CancelToken();
    try {
      await SseClient.requestStream(
        path: '/ai/chat/stream',
        body: {
          'model_config_id': state.selectedModel!.id,
          'system_prompt': state.chatConfig?.systemPrompt ?? '',
          'kb_ids': state.chatConfig?.kbIds ?? <int>[],
          'temperature': state.chatConfig?.temperature ?? 0.7,
          'max_tokens': state.chatConfig?.maxTokens ?? 2048,
          'chat_config_id': state.chatConfig?.id,
          'session_id': state.sessionId,
          'messages': history,
        },
        onEvent: (raw) => _applyEvent(messageIndex, ChatEvent.fromJson(raw)),
        cancelToken: _cancelToken,
      );
      _finishStreaming(messageIndex);
    } on ApiException catch (e) {
      if (_stopped) {
        _finishStreaming(messageIndex);
      } else {
        _failMessage(messageIndex, e.message);
      }
    } catch (e) {
      if (_stopped) {
        _finishStreaming(messageIndex);
      } else {
        _failMessage(messageIndex, '对话异常：$e');
      }
    }
  }

  /// 中断当前回复
  void stop() {
    if (!state.busy) return;
    _stopped = true;
    _cancelToken?.cancel();
    final messages = [...state.messages];
    final last = messages.isEmpty ? null : messages.last;
    if (last != null && last.streaming) {
      messages[messages.length - 1] = last.copyWith(streaming: false);
    }
    state = state.copyWith(busy: false, messages: messages);
  }

  void _applyEvent(int index, ChatEvent event) {
    final messages = [...state.messages];
    if (index >= messages.length) return;
    final msg = messages[index];
    final nextStatuses = [...msg.statuses];
    if (event.status != null && event.status!.isNotEmpty && !nextStatuses.contains(event.status)) {
      nextStatuses.add(event.status!);
    }
    messages[index] = msg.copyWith(
      content: event.content != null ? msg.content + event.content! : msg.content,
      thinking: event.thinking != null ? msg.thinking + event.thinking! : msg.thinking,
      statuses: nextStatuses,
      sources: event.sources.isNotEmpty ? event.sources : msg.sources,
      references: event.references.isNotEmpty ? event.references : msg.references,
      webErrors: event.webErrors.isNotEmpty ? event.webErrors : msg.webErrors,
    );
    state = state.copyWith(messages: messages);
  }

  void _finishStreaming(int index) {
    final messages = [...state.messages];
    if (index < messages.length && messages[index].streaming) {
      messages[index] = messages[index].copyWith(streaming: false);
    }
    state = state.copyWith(busy: false, messages: messages);
  }

  void _failMessage(int index, String message) {
    final messages = [...state.messages];
    if (index < messages.length) {
      messages[index] = messages[index].copyWith(streaming: false, error: message);
    }
    state = state.copyWith(busy: false, messages: messages);
  }
}
