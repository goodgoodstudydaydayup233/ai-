import '../../../core/network/dio_client.dart';
import '../../models/ai/oper_log.dart';
import '../../models/page_result.dart';

/// 操作审计日志 API（/ai/oper-logs，仅本人数据、只读）
class OperLogRepository {
  OperLogRepository._();

  static Future<PageResult<OperLogData>> list({
    int page = 1,
    int pageSize = 20,
    String? keyword,
    String? status,
    String? action,
  }) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/oper-logs',
      queryParameters: {
        'page': page,
        'pageSize': pageSize,
        if (keyword != null && keyword.isNotEmpty) 'keyword': keyword,
        if (status != null && status.isNotEmpty) 'status': status,
        if (action != null && action.isNotEmpty) 'action': action,
      },
    );
    return PageResult.fromJson(data ?? const {}, OperLogData.fromJson);
  }
}
