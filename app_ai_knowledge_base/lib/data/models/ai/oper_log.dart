/// 操作审计日志
class OperLogData {
  final int id;
  final String userId;
  final String? username;
  final String module;
  final String action;
  final String method;
  final String path;
  final String? params;
  final String status;

  /// 0-成功 1-失败
  final String? errorMessage;
  final String? ip;
  final int durationMs;
  final String createdAt;

  const OperLogData({
    required this.id,
    required this.userId,
    this.username,
    this.module = '',
    this.action = '',
    this.method = '',
    this.path = '',
    this.params,
    this.status = '0',
    this.errorMessage,
    this.ip,
    this.durationMs = 0,
    this.createdAt = '',
  });

  factory OperLogData.fromJson(Map<String, dynamic> json) => OperLogData(
        id: (json['id'] as num?)?.toInt() ?? 0,
        userId: json['user_id'] as String? ?? '',
        username: json['username'] as String?,
        module: json['module'] as String? ?? '',
        action: json['action'] as String? ?? '',
        method: json['method'] as String? ?? '',
        path: json['path'] as String? ?? '',
        params: json['params'] as String?,
        status: json['status'] as String? ?? '0',
        errorMessage: json['error_message'] as String?,
        ip: json['ip'] as String?,
        durationMs: (json['duration_ms'] as num?)?.toInt() ?? 0,
        createdAt: json['created_at'] as String? ?? '',
      );
}
