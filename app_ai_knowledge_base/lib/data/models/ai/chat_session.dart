/// 对话会话数据模型（会话记录能力）
///
/// 会话是对话的最小容器（类似豆包/聊天工具），用户可增删改（仅重命名）查；
/// 消息历史随会话详情返回，供切换会话后回看。字段与 Python 服务契约一致（snake_case）。
library;

/// 会话消息（详情内消息历史）
class ChatMessageData {
  final int id;
  final int sessionId;
  final String role; // user / assistant
  final String content;

  /// 消息元数据：thinking / references / sources / web_errors，无则为 null
  final Map<String, dynamic>? meta;
  final String createdAt;

  const ChatMessageData({
    required this.id,
    required this.sessionId,
    required this.role,
    required this.content,
    this.meta,
    required this.createdAt,
  });

  factory ChatMessageData.fromJson(Map<String, dynamic> json) => ChatMessageData(
        id: (json['id'] as num?)?.toInt() ?? 0,
        sessionId: (json['session_id'] as num?)?.toInt() ?? 0,
        role: json['role'] as String? ?? '',
        content: json['content'] as String? ?? '',
        meta: json['meta'] is Map<String, dynamic> ? json['meta'] as Map<String, dynamic> : null,
        createdAt: json['created_at'] as String? ?? '',
      );
}

/// 对话会话（列表项）
class ChatSessionData {
  final int id;

  /// 归属用户 ID（网关透传；管理员视角区分不同用户会话）
  final String userId;

  /// 所属用户名（网关列表接口按 user_id 注入）
  final String? username;
  final int? chatConfigId;
  final int? modelConfigId;
  final String title;
  final int messageCount;
  final String? lastMessageAt;
  final String createdAt;
  final String updatedAt;

  const ChatSessionData({
    required this.id,
    this.userId = '',
    this.username,
    this.chatConfigId,
    this.modelConfigId,
    this.title = '',
    this.messageCount = 0,
    this.lastMessageAt,
    this.createdAt = '',
    this.updatedAt = '',
  });

  factory ChatSessionData.fromJson(Map<String, dynamic> json) => ChatSessionData(
        id: (json['id'] as num?)?.toInt() ?? 0,
        userId: json['user_id'] as String? ?? '',
        username: json['username'] as String?,
        chatConfigId: (json['chat_config_id'] as num?)?.toInt(),
        modelConfigId: (json['model_config_id'] as num?)?.toInt(),
        title: json['title'] as String? ?? '',
        messageCount: (json['message_count'] as num?)?.toInt() ?? 0,
        lastMessageAt: json['last_message_at'] as String?,
        createdAt: json['created_at'] as String? ?? '',
        updatedAt: json['updated_at'] as String? ?? '',
      );
}

/// 会话详情（含消息历史）
class ChatSessionDetailData extends ChatSessionData {
  final List<ChatMessageData> messages;

  const ChatSessionDetailData({
    required int id,
    String userId = '',
    String? username,
    int? chatConfigId,
    int? modelConfigId,
    String title = '',
    int messageCount = 0,
    String? lastMessageAt,
    String createdAt = '',
    String updatedAt = '',
    this.messages = const [],
  }) : super(
          id: id,
          userId: userId,
          username: username,
          chatConfigId: chatConfigId,
          modelConfigId: modelConfigId,
          title: title,
          messageCount: messageCount,
          lastMessageAt: lastMessageAt,
          createdAt: createdAt,
          updatedAt: updatedAt,
        );

  factory ChatSessionDetailData.fromJson(Map<String, dynamic> json) {
    final base = ChatSessionData.fromJson(json);
    return ChatSessionDetailData(
      id: base.id,
      userId: base.userId,
      username: base.username,
      chatConfigId: base.chatConfigId,
      modelConfigId: base.modelConfigId,
      title: base.title,
      messageCount: base.messageCount,
      lastMessageAt: base.lastMessageAt,
      createdAt: base.createdAt,
      updatedAt: base.updatedAt,
      messages: (json['messages'] as List?)
              ?.whereType<Map<String, dynamic>>()
              .map(ChatMessageData.fromJson)
              .toList() ??
          const [],
    );
  }
}
