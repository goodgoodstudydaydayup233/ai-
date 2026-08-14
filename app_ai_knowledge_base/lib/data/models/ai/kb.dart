/// 知识库数据
class Kb {
  final int id;
  final String name;
  final String? description;

  /// 作用域：user-用户级 / shared-共享级
  final String scope;

  /// 向量库后端：milvus / chroma
  final String vectorBackend;
  final int fileCount;
  final String disabled;
  final String createdAt;
  final String updatedAt;

  const Kb({
    required this.id,
    required this.name,
    this.description,
    this.scope = 'user',
    this.vectorBackend = 'chroma',
    this.fileCount = 0,
    this.disabled = '0',
    this.createdAt = '',
    this.updatedAt = '',
  });

  factory Kb.fromJson(Map<String, dynamic> json) => Kb(
        id: (json['id'] as num?)?.toInt() ?? 0,
        name: json['name'] as String? ?? '',
        description: json['description'] as String?,
        scope: json['scope'] as String? ?? 'user',
        vectorBackend: json['vector_backend'] as String? ?? 'chroma',
        fileCount: (json['file_count'] as num?)?.toInt() ?? 0,
        disabled: json['disabled'] as String? ?? '0',
        createdAt: json['created_at'] as String? ?? '',
        updatedAt: json['updated_at'] as String? ?? '',
      );
}

/// 向量库后端可用性状态
class VectorBackendStatus {
  final bool available;
  final String? reason;

  const VectorBackendStatus({required this.available, this.reason});

  factory VectorBackendStatus.fromJson(Map<String, dynamic> json) =>
      VectorBackendStatus(
        available: json['available'] == true,
        reason: json['reason'] as String?,
      );
}

/// 向量库后端可用性探测结果
class VectorBackendsData {
  final VectorBackendStatus? milvus;
  final VectorBackendStatus? chroma;

  const VectorBackendsData({this.milvus, this.chroma});

  factory VectorBackendsData.fromJson(Map<String, dynamic> json) => VectorBackendsData(
        milvus: json['milvus'] is Map<String, dynamic>
            ? VectorBackendStatus.fromJson(json['milvus'] as Map<String, dynamic>)
            : null,
        chroma: json['chroma'] is Map<String, dynamic>
            ? VectorBackendStatus.fromJson(json['chroma'] as Map<String, dynamic>)
            : null,
      );
}
