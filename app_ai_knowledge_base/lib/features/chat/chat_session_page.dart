import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../data/models/ai/model_config.dart';
import '../../data/providers/auth_providers.dart';
import '../../shared/widgets/loading_view.dart';
import 'chat_session_provider.dart';

/// 对话会话页：模型选择 + 流式对话 + 会话记录回看
///
/// - [sessionId] 非空：会话模式，加载该会话的历史消息并回填其配置/模型
/// - [sessionId] 为空：新对话模式，发送首条消息时自动新建会话落库
class ChatSessionPage extends ConsumerStatefulWidget {
  final int? sessionId;
  final int configId;
  final int modelId;

  const ChatSessionPage({super.key, this.sessionId, this.configId = 0, this.modelId = 0});

  @override
  ConsumerState<ChatSessionPage> createState() => _ChatSessionPageState();
}

class _ChatSessionPageState extends ConsumerState<ChatSessionPage> {
  final _inputController = TextEditingController();
  final _scrollController = ScrollController();

  @override
  void initState() {
    super.initState();
    Future.microtask(
      () => ref
          .read(chatSessionProvider.notifier)
          .init(sessionId: widget.sessionId, configId: widget.configId, modelId: widget.modelId),
    );
  }

  @override
  void dispose() {
    _inputController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollController.hasClients) {
        _scrollController.animateTo(
          _scrollController.position.maxScrollExtent,
          duration: const Duration(milliseconds: 200),
          curve: Curves.easeOut,
        );
      }
    });
  }

  void _send() {
    final text = _inputController.text;
    if (text.trim().isEmpty) return;
    _inputController.clear();
    ref.read(chatSessionProvider.notifier).sendMessage(text);
    _scrollToBottom();
  }

  /// 模型展示标题：超级管理员可见全部配置，追加归属用户以便区分"用的谁的配置"
  String _modelTitle(ModelConfigData model, bool isSuperAdmin) {
    if (!isSuperAdmin || (model.username?.isNotEmpty ?? false) == false) return model.name;
    return '${model.name}（@${model.username}）';
  }

  /// 弹出 AI 配置选择列表（可切换当前对话使用的 AI 配置）
  void _showConfigMenu() {
    final state = ref.read(chatSessionProvider);
    final configs = state.configs;
    if (configs.length < 2) return;
    final isSuperAdmin = ref.read(authControllerProvider).isSuperAdmin;
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) {
        final notifier = ref.read(chatSessionProvider.notifier);
        return SafeArea(
          child: ListView(
            shrinkWrap: true,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                child: Text(
                  '切换 AI 配置',
                  style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Colors.grey.shade700),
                ),
              ),
              for (final config in configs)
                ListTile(
                  leading: Icon(
                    Icons.smart_toy_outlined,
                    color: config.id == state.chatConfig?.id
                        ? Theme.of(context).colorScheme.primary
                        : Colors.grey.shade400,
                  ),
                  title: Row(
                    children: [
                      Flexible(
                        child: Text(
                          config.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: TextStyle(
                            color: config.id == state.chatConfig?.id
                                ? Theme.of(context).colorScheme.primary
                                : null,
                            fontWeight: config.id == state.chatConfig?.id ? FontWeight.w600 : null,
                          ),
                        ),
                      ),
                      // 超级管理员可见全部配置，条目追加归属用户以区分
                      if (isSuperAdmin && (config.username?.isNotEmpty ?? false)) ...[
                        const SizedBox(width: 6),
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                          decoration: BoxDecoration(
                            color: Colors.grey.withValues(alpha: 0.12),
                            borderRadius: BorderRadius.circular(4),
                          ),
                          child: Text(
                            '@${config.username}',
                            style: TextStyle(fontSize: 10, color: Colors.grey.shade600),
                          ),
                        ),
                      ],
                    ],
                  ),
                  subtitle: config.greeting?.isNotEmpty == true
                      ? Text(config.greeting!, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12))
                      : null,
                  trailing: config.id == state.chatConfig?.id ? const Icon(Icons.check) : null,
                  onTap: () {
                    Navigator.pop(sheetContext);
                    if (config.id != state.chatConfig?.id) {
                      notifier.changeConfig(config.id);
                    }
                  },
                ),
            ],
          ),
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(chatSessionProvider);
    final notifier = ref.read(chatSessionProvider.notifier);
    final isSuperAdmin = ref.watch(authControllerProvider).isSuperAdmin;

    return Scaffold(
      appBar: AppBar(
        title: Column(
          children: [
            InkWell(
              onTap: _showConfigMenu,
              borderRadius: BorderRadius.circular(6),
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Flexible(
                    child: Text(
                      state.chatConfig?.name ?? 'AI 对话',
                      style: const TextStyle(fontSize: 16),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  if (state.configs.length > 1)
                    Icon(Icons.arrow_drop_down, size: 20, color: Colors.grey.shade600),
                ],
              ),
            ),
            if (state.models.isNotEmpty)
              Text(
                state.selectedModel == null ? '选择模型' : _modelTitle(state.selectedModel!, isSuperAdmin),
                style: TextStyle(fontSize: 11, color: Colors.grey.shade600, fontWeight: FontWeight.normal),
              ),
          ],
        ),
        actions: [
          IconButton(
            tooltip: '新对话',
            icon: const Icon(Icons.add_comment_outlined),
            onPressed: () {
              _inputController.clear();
              notifier.startNewChat();
              _scrollToBottom();
            },
          ),
          if (state.models.length > 1)
            PopupMenuButton<int>(
              tooltip: '切换模型',
              icon: const Icon(Icons.swap_horiz),
              onSelected: notifier.changeModel,
              itemBuilder: (context) => [
                for (final m in state.models)
                  PopupMenuItem(
                    value: m.id,
                    child: Row(
                      children: [
                        Icon(
                          m.id == state.selectedModel?.id ? Icons.radio_button_checked : Icons.radio_button_off,
                          size: 18,
                          color: m.id == state.selectedModel?.id
                              ? Theme.of(context).colorScheme.primary
                              : Colors.grey,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Column(
                            mainAxisSize: MainAxisSize.min,
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(m.name, maxLines: 1, overflow: TextOverflow.ellipsis),
                              // 超级管理员可见全部配置，菜单项追加归属用户以区分
                              if (isSuperAdmin && (m.username?.isNotEmpty ?? false))
                                Text(
                                  '@${m.username}',
                                  style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                                ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
        ],
      ),
      body: _buildBody(state, notifier),
    );
  }

  Widget _buildBody(ChatSessionState state, ChatSessionNotifier notifier) {
    if (state.loading) return const LoadingView(text: '加载配置中...');
    if (state.error != null && state.chatConfig == null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(state.error!, textAlign: TextAlign.center, style: const TextStyle(color: Colors.red)),
              const SizedBox(height: 16),
              FilledButton.tonal(onPressed: () => Navigator.pop(context), child: const Text('返回')),
            ],
          ),
        ),
      );
    }
    if (!state.ready) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(
            state.models.isEmpty ? '暂无可用模型配置，请到「我的 → 模型配置」创建' : '会话初始化失败',
            textAlign: TextAlign.center,
            style: TextStyle(color: Colors.grey.shade600),
          ),
        ),
      );
    }

    return Column(
      children: [
        Expanded(
          child: state.messages.isEmpty
              ? _buildEmpty(state)
              : ListView.builder(
                  controller: _scrollController,
                  padding: const EdgeInsets.all(16),
                  itemCount: state.messages.length,
                  itemBuilder: (context, index) =>
                      _MessageBubble(message: state.messages[index]),
                ),
        ),
        _buildInputBar(state, notifier),
      ],
    );
  }

  Widget _buildEmpty(ChatSessionState state) {
    final greeting = (state.chatConfig?.greeting ?? '').trim();
    final prompt = (state.chatConfig?.systemPrompt ?? '').trim();
    final placeholder =
        greeting.isNotEmpty ? greeting : (prompt.isNotEmpty ? prompt : '开始与 AI 对话吧');
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.chat_bubble_outline, size: 56, color: Colors.grey.shade300),
            const SizedBox(height: 12),
            Text(
              placeholder,
              textAlign: TextAlign.center,
              maxLines: 4,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(color: Colors.grey.shade500, fontSize: 13, height: 1.5),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildInputBar(ChatSessionState state, ChatSessionNotifier notifier) {
    return SafeArea(
      top: false,
      child: Container(
        padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
        decoration: BoxDecoration(
          color: Colors.white,
          border: Border(top: BorderSide(color: Colors.grey.shade200)),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            Expanded(
              child: TextField(
                controller: _inputController,
                minLines: 1,
                maxLines: 4,
                decoration: const InputDecoration(hintText: '输入消息...'),
                onSubmitted: (_) => _send(),
              ),
            ),
            const SizedBox(width: 8),
            state.busy
                ? IconButton.filled(
                    tooltip: '停止',
                    onPressed: notifier.stop,
                    icon: const Icon(Icons.stop),
                  )
                : IconButton.filled(
                    tooltip: '发送',
                    onPressed: state.ready ? _send : null,
                    icon: const Icon(Icons.send),
                  ),
          ],
        ),
      ),
    );
  }
}

/// 消息气泡
class _MessageBubble extends StatelessWidget {
  final ChatMessage message;

  const _MessageBubble({required this.message});

  @override
  Widget build(BuildContext context) {
    final isUser = message.role == 'user';
    if (isUser) {
      return Align(
        alignment: Alignment.centerRight,
        child: Container(
          margin: const EdgeInsets.only(bottom: 12),
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          constraints: const BoxConstraints(maxWidth: 300),
          decoration: BoxDecoration(
            color: Theme.of(context).colorScheme.primary,
            borderRadius: const BorderRadius.only(
              topLeft: Radius.circular(14),
              topRight: Radius.circular(14),
              bottomLeft: Radius.circular(14),
              bottomRight: Radius.circular(4),
            ),
          ),
          child: Text(
            message.content,
            style: const TextStyle(color: Colors.white, fontSize: 15, height: 1.4),
          ),
        ),
      );
    }

    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const CircleAvatar(
                radius: 14,
                backgroundColor: Color(0xFF4F6EF7),
                child: Icon(Icons.auto_awesome, size: 16, color: Colors.white),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.grey.shade200),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (message.streaming && message.statuses.isNotEmpty)
                        ...message.statuses.map(
                          (s) => Padding(
                            padding: const EdgeInsets.only(bottom: 4),
                            child: Row(
                              children: [
                                const SizedBox(
                                  width: 10,
                                  height: 10,
                                  child: CircularProgressIndicator(strokeWidth: 1.5),
                                ),
                                const SizedBox(width: 6),
                                Flexible(child: Text(s, style: TextStyle(fontSize: 12, color: Colors.grey.shade600))),
                              ],
                            ),
                          ),
                        ),
                      if (message.thinking.isNotEmpty)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: _ThinkingBlock(thinking: message.thinking),
                        ),
                      if (message.content.isNotEmpty)
                        MarkdownBody(
                          data: message.content,
                          selectable: true,
                          styleSheet: MarkdownStyleSheet(
                            p: const TextStyle(fontSize: 15, height: 1.5),
                            code: const TextStyle(fontSize: 13, backgroundColor: Color(0xFFF0F1F3)),
                            codeblockDecoration: BoxDecoration(
                              color: const Color(0xFFF5F6F8),
                              borderRadius: BorderRadius.circular(6),
                            ),
                          ),
                        ),
                      if (message.error != null) ...[
                        const SizedBox(height: 8),
                        Text(
                          message.error!,
                          style: TextStyle(fontSize: 13, color: Theme.of(context).colorScheme.error),
                        ),
                      ],
                      if (message.webErrors.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        for (final e in message.webErrors)
                          Container(
                            margin: const EdgeInsets.only(bottom: 4),
                            padding: const EdgeInsets.all(8),
                            decoration: BoxDecoration(
                              color: Colors.orange.withValues(alpha: 0.08),
                              borderRadius: BorderRadius.circular(6),
                            ),
                            child: Text(
                              '联网搜索失败（${e.provider}）：${e.message}',
                              style: const TextStyle(fontSize: 12, color: Color(0xFFB25E09)),
                            ),
                          ),
                      ],
                      if (message.sources.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 6,
                          runSpacing: 4,
                          children: [
                            for (final s in message.sources)
                              ActionChip(
                                label: Text(
                                  s.title,
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: const TextStyle(fontSize: 12),
                                ),
                                visualDensity: VisualDensity.compact,
                                onPressed: () => launchUrl(Uri.parse(s.url), mode: LaunchMode.externalApplication),
                              ),
                          ],
                        ),
                      ],
                      if (message.references.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 6,
                          runSpacing: 4,
                          children: [
                            for (final r in message.references)
                              Chip(
                                avatar: const Icon(Icons.description_outlined, size: 14),
                                label: Text(r.fileName, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 11)),
                                visualDensity: VisualDensity.compact,
                              ),
                          ],
                        ),
                      ],
                      if (message.streaming) ...[
                        const SizedBox(height: 4),
                        Align(
                          alignment: Alignment.centerLeft,
                          child: SizedBox(
                            width: 14,
                            height: 14,
                            child: message.content.isEmpty
                                ? const CircularProgressIndicator(strokeWidth: 2)
                                : CustomPaint(painter: _TypingIndicatorPainter()),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}

/// 思考内容（默认折叠）
class _ThinkingBlock extends StatefulWidget {
  final String thinking;

  const _ThinkingBlock({required this.thinking});

  @override
  State<_ThinkingBlock> createState() => _ThinkingBlockState();
}

class _ThinkingBlockState extends State<_ThinkingBlock> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        color: Colors.grey.shade50,
        borderRadius: BorderRadius.circular(8),
        border: Border.all(color: Colors.grey.shade200),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          InkWell(
            onTap: () => setState(() => _expanded = !_expanded),
            child: Row(
              children: [
                Icon(
                  _expanded ? Icons.unfold_less : Icons.unfold_more,
                  size: 14,
                  color: Colors.grey.shade500,
                ),
                const SizedBox(width: 4),
                Text('思考过程', style: TextStyle(fontSize: 12, color: Colors.grey.shade500)),
              ],
            ),
          ),
          if (_expanded)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text(
                widget.thinking,
                style: TextStyle(fontSize: 12, color: Colors.grey.shade600, height: 1.5),
              ),
            ),
        ],
      ),
    );
  }
}

/// 打字光标指示器
class _TypingIndicatorPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = const Color(0xFF4F6EF7)
      ..style = PaintingStyle.fill;
    final r = size.width / 6;
    for (var i = 0; i < 3; i++) {
      canvas.drawCircle(Offset(r * (i * 2 + 1), size.height / 2), r, paint);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
