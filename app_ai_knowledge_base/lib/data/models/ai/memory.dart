/// 记忆类型
class MemoryCategory {
  MemoryCategory._();
  static const String userProfile = 'user_profile';
  static const String fact = 'fact';
  static const String preference = 'preference';
  static const String general = 'general';

  static const List<String> values = [userProfile, fact, preference, general];

  static String label(String? category) {
    switch (category) {
      case userProfile:
        return '用户画像';
      case fact:
        return '事实';
      case preference:
        return '偏好';
      case general:
        return '通用';
      default:
        return '通用';
    }
  }
}

/// 长期记忆条目
class MemoryData {
  final int id;
  final String userId;
  final int chatConfigId;
  final String? chatConfigName;
  final String? memoryVectorBackend;
  final String content;
  final String category;
  final int importance;
  final String source;
  final String status;
  final String createdAt;
  final String updatedAt;

  const MemoryData({
    required this.id,
    required this.userId,
    required this.chatConfigId,
    this.chatConfigName,
    this.memoryVectorBackend,
    this.content = '',
    this.category = MemoryCategory.general,
    this.importance = 1,
    this.source = 'manual',
    this.status = '0',
    this.createdAt = '',
    this.updatedAt = '',
  });

  factory MemoryData.fromJson(Map<String, dynamic> json) => MemoryData(
        id: (json['id'] as num?)?.toInt() ?? 0,
        userId: json['user_id'] as String? ?? '',
        chatConfigId: (json['chat_config_id'] as num?)?.toInt() ?? 0,
        chatConfigName: json['chat_config_name'] as String?,
        memoryVectorBackend: json['memory_vector_backend'] as String?,
        content: json['content'] as String? ?? '',
        category: json['category'] as String? ?? MemoryCategory.general,
        importance: (json['importance'] as num?)?.toInt() ?? 1,
        source: json['source'] as String? ?? 'manual',
        status: json['status'] as String? ?? '0',
        createdAt: json['created_at'] as String? ?? '',
        updatedAt: json['updated_at'] as String? ?? '',
      );
}
