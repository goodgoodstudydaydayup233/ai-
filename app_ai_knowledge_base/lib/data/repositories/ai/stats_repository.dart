import '../../../core/network/dio_client.dart';
import '../../models/ai/stats.dart';

/// AI 领域统计 API（/ai/stats）
class StatsRepository {
  StatsRepository._();

  /// 统计总览
  static Future<StatsSummaryData> summary() async {
    final data = await DioClient.get<Map<String, dynamic>>('/ai/stats/summary');
    return StatsSummaryData.fromJson(data ?? const {});
  }

  /// 事件指标近 N 日趋势
  static Future<StatsTrendData> trend(String metric, int days) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/stats/trend',
      queryParameters: {'metric': metric, 'days': days},
    );
    return StatsTrendData.fromJson(data ?? const {});
  }
}
