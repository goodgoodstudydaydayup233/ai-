/// 知识库参考文件（AI 配置开启"返回参考文件"时随 SSE 返回）
class ChatReference {
  final int docId;
  final String fileName;

  const ChatReference({required this.docId, required this.fileName});

  factory ChatReference.fromJson(Map<String, dynamic> json) => ChatReference(
        docId: (json['doc_id'] as num?)?.toInt() ?? 0,
        fileName: json['file_name'] as String? ?? '',
      );
}

/// 联网搜索来源
class ChatSource {
  final String title;
  final String url;

  const ChatSource({required this.title, required this.url});

  factory ChatSource.fromJson(Map<String, dynamic> json) => ChatSource(
        title: json['title'] as String? ?? '',
        url: json['url'] as String? ?? '',
      );
}

/// 联网搜索失败信息
class ChatWebError {
  final String provider;
  final String code;
  final String message;
  final String explanation;

  const ChatWebError({
    required this.provider,
    required this.code,
    required this.message,
    required this.explanation,
  });

  factory ChatWebError.fromJson(Map<String, dynamic> json) => ChatWebError(
        provider: json['provider'] as String? ?? '',
        code: json['code'] as String? ?? '',
        message: json['message'] as String? ?? '',
        explanation: json['explanation'] as String? ?? '',
      );
}

/// SSE 流式对话事件（Python 侧契约）
///
/// 字段：status / thinking / content / references / web_errors / sources / error
class ChatEvent {
  final String? status;
  final String? thinking;
  final String? content;
  final List<ChatReference> references;
  final List<ChatWebError> webErrors;
  final List<ChatSource> sources;
  final String? error;

  const ChatEvent({
    this.status,
    this.thinking,
    this.content,
    this.references = const [],
    this.webErrors = const [],
    this.sources = const [],
    this.error,
  });

  factory ChatEvent.fromJson(Map<String, dynamic> json) => ChatEvent(
        status: json['status'] as String?,
        thinking: json['thinking'] as String?,
        content: json['content'] as String?,
        references: (json['references'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(ChatReference.fromJson)
                .toList() ??
            const [],
        webErrors: (json['web_errors'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(ChatWebError.fromJson)
                .toList() ??
            const [],
        sources: (json['sources'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(ChatSource.fromJson)
                .toList() ??
            const [],
        error: json['error'] as String?,
      );
}
