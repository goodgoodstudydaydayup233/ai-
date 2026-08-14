import '../../../core/network/dio_client.dart';
import '../../models/ai/chat_config.dart';
import '../../models/page_result.dart';

/// AI 助手配置 API（/ai/chat-configs）
class ChatConfigRepository {
  ChatConfigRepository._();

  static Future<PageResult<ChatConfigData>> list({
    int page = 1,
    int pageSize = 10,
    String? keyword,
    String? status,
  }) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/chat-configs',
      queryParameters: {
        'page': page,
        'pageSize': pageSize,
        if (keyword != null && keyword.isNotEmpty) 'keyword': keyword,
        if (status != null && status.isNotEmpty) 'status': status,
      },
    );
    return PageResult.fromJson(data ?? const {}, ChatConfigData.fromJson);
  }

  static Future<ChatConfigData> detail(int id) async {
    final data = await DioClient.get<Map<String, dynamic>>('/ai/chat-configs/$id');
    return ChatConfigData.fromJson(data ?? const {});
  }

  static Future<ChatConfigData> create(ChatConfigData config) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/ai/chat-configs',
      data: config.toParams(),
    );
    return ChatConfigData.fromJson(data ?? const {});
  }

  static Future<ChatConfigData> update(int id, ChatConfigData config) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/chat-configs/$id',
      data: config.toParams(),
    );
    return ChatConfigData.fromJson(data ?? const {});
  }

  static Future<void> remove(int id) async {
    await DioClient.delete<void>('/ai/chat-configs/$id');
  }
}
