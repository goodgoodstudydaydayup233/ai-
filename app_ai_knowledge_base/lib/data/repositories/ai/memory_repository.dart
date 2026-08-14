import '../../../core/network/dio_client.dart';
import '../../models/ai/memory.dart';
import '../../models/page_result.dart';

/// 长期记忆 API（/ai/memories）
class MemoryRepository {
  MemoryRepository._();

  static Future<PageResult<MemoryData>> list({
    int page = 1,
    int pageSize = 20,
    int? chatConfigId,
    String? keyword,
  }) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/memories',
      queryParameters: {
        'page': page,
        'pageSize': pageSize,
        if (chatConfigId != null) 'chatConfigId': chatConfigId,
        if (keyword != null && keyword.isNotEmpty) 'keyword': keyword,
      },
    );
    return PageResult.fromJson(data ?? const {}, MemoryData.fromJson);
  }

  static Future<MemoryData> create({
    required int chatConfigId,
    required String content,
    String? category,
    int? importance,
  }) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/ai/memories',
      data: {
        'chat_config_id': chatConfigId,
        'content': content,
        if (category != null && category.isNotEmpty) 'category': category,
        if (importance != null) 'importance': importance,
      },
    );
    return MemoryData.fromJson(data ?? const {});
  }

  static Future<MemoryData> update(
    int id, {
    String? content,
    String? category,
    int? importance,
    String? status,
  }) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/memories/$id',
      data: {
        if (content != null) 'content': content,
        if (category != null && category.isNotEmpty) 'category': category,
        if (importance != null) 'importance': importance,
        if (status != null) 'status': status,
      },
    );
    return MemoryData.fromJson(data ?? const {});
  }

  static Future<void> remove(int id) async {
    await DioClient.delete<void>('/ai/memories/$id');
  }

  /// 清理过期记忆
  static Future<int> cleanup() async {
    final data = await DioClient.post<Map<String, dynamic>>('/ai/memories/cleanup');
    return (data?['cleaned'] as num?)?.toInt() ?? 0;
  }
}
