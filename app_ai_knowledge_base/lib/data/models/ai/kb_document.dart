/// 文档解析状态
class ParseStatus {
  ParseStatus._();
  static const String pending = 'pending';
  static const String parsing = 'parsing';
  static const String success = 'success';
  static const String failed = 'failed';

  static String label(String? status) {
    switch (status) {
      case pending:
        return '待解析';
      case parsing:
        return '解析中';
      case success:
        return '已解析';
      case failed:
        return '解析失败';
      default:
        return status ?? '未知';
    }
  }
}

/// 知识库文档数据
class KbDocument {
  final int id;
  final int kbId;
  final String fileName;
  final int fileSize;
  final String? fileType;
  final String parseStatus;

  /// 解析阶段明细：parsing 时为子步骤、failed 时为异常原因
  final String? parseDetail;
  final String createdAt;

  const KbDocument({
    required this.id,
    required this.kbId,
    required this.fileName,
    this.fileSize = 0,
    this.fileType,
    this.parseStatus = ParseStatus.pending,
    this.parseDetail,
    this.createdAt = '',
  });

  factory KbDocument.fromJson(Map<String, dynamic> json) => KbDocument(
        id: (json['id'] as num?)?.toInt() ?? 0,
        kbId: (json['kb_id'] as num?)?.toInt() ?? 0,
        fileName: json['file_name'] as String? ?? '',
        fileSize: (json['file_size'] as num?)?.toInt() ?? 0,
        fileType: json['file_type'] as String?,
        parseStatus: json['parse_status'] as String? ?? ParseStatus.pending,
        parseDetail: json['parse_detail'] as String?,
        createdAt: json['created_at'] as String? ?? '',
      );
}
