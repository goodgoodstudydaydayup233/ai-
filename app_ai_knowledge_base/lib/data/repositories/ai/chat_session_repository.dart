import '../../../core/network/dio_client.dart';
import '../../models/ai/chat_session.dart';
import '../../models/page_result.dart';

/// 对话会话 API（/ai/chat-sessions）
///
/// 会话记录能力：列表（普通用户仅本人；超管可按 userId 筛选）、详情（含消息历史）、
/// 新建、重命名（仅本人）、删除（仅本人）。
class ChatSessionRepository {
  ChatSessionRepository._();

  /// 会话分页列表（按最近活跃倒序；超管传 userId 查看指定用户）
  static Future<PageResult<ChatSessionData>> list({
    int page = 1,
    int pageSize = 10,
    String? keyword,
    String? userId,
  }) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/chat-sessions',
      queryParameters: {
        'page': page,
        'pageSize': pageSize,
        if (keyword != null && keyword.isNotEmpty) 'keyword': keyword,
        if (userId != null && userId.isNotEmpty) 'userId': userId,
      },
    );
    return PageResult.fromJson(data ?? const {}, ChatSessionData.fromJson);
  }

  /// 会话详情（含消息历史）
  static Future<ChatSessionDetailData> detail(int id) async {
    final data = await DioClient.get<Map<String, dynamic>>('/ai/chat-sessions/$id');
    return ChatSessionDetailData.fromJson(data ?? const {});
  }

  /// 新建会话（字段均可选，省略 title 时由服务端默认"新对话"）
  static Future<ChatSessionData> create({
    int? chatConfigId,
    int? modelConfigId,
    String? title,
  }) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/ai/chat-sessions',
      data: {
        if (chatConfigId != null) 'chat_config_id': chatConfigId,
        if (modelConfigId != null) 'model_config_id': modelConfigId,
        if (title != null && title.isNotEmpty) 'title': title,
      },
    );
    return ChatSessionData.fromJson(data ?? const {});
  }

  /// 重命名会话（仅本人可操作）
  static Future<ChatSessionData> rename(int id, String title) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/chat-sessions/$id',
      data: {'title': title},
    );
    return ChatSessionData.fromJson(data ?? const {});
  }

  /// 软删会话（仅本人可操作）
  static Future<void> remove(int id) async {
    await DioClient.delete<void>('/ai/chat-sessions/$id');
  }
}
