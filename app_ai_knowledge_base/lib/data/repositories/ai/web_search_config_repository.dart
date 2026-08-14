import '../../../core/network/dio_client.dart';
import '../../models/ai/web_search_config.dart';

/// 联网搜索配置 API（/ai/web-search-configs）
class WebSearchConfigRepository {
  WebSearchConfigRepository._();

  /// 当前用户全部配置（用户级 + 共享级）
  static Future<List<WebSearchConfigData>> current() async {
    final data = await DioClient.get<List<dynamic>>('/ai/web-search-configs/current');
    return (data ?? [])
        .whereType<Map<String, dynamic>>()
        .map(WebSearchConfigData.fromJson)
        .toList();
  }

  /// 保存（upsert；api_key 留空不修改原 Key）
  static Future<WebSearchConfigData> save(Map<String, dynamic> params) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/web-search-configs/current',
      data: params,
    );
    return WebSearchConfigData.fromJson(data ?? const {});
  }

  /// 清除指定服务商配置
  static Future<void> removeCurrent(String provider) async {
    await DioClient.delete<void>('/ai/web-search-configs/current/$provider');
  }

  /// 读取"共享回退"偏好
  static Future<WebSearchPrefData> pref() async {
    final data = await DioClient.get<Map<String, dynamic>>('/ai/web-search-configs/pref');
    return WebSearchPrefData.fromJson(data ?? const {});
  }

  /// 设置"共享回退"偏好
  static Future<WebSearchPrefData> setPref(bool useShared) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/web-search-configs/pref',
      data: {'use_shared': useShared},
    );
    return WebSearchPrefData.fromJson(data ?? const {});
  }
}
