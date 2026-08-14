import '../../../core/network/dio_client.dart';
import '../../models/ai/model_config.dart';
import '../../models/page_result.dart';

/// 模型配置 API（/ai/model-configs）
class ModelConfigRepository {
  ModelConfigRepository._();

  static Future<PageResult<ModelConfigData>> list({
    int page = 1,
    int pageSize = 10,
    String? keyword,
    String? provider,
    /// 仅返回当前用户可对话的模型（本人用户级 + 共享级），
    /// 供"选模型即用"的对话场景使用，避免管理员看到他人 user-level 模型后对话失败
    bool? usableOnly,
  }) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/model-configs',
      queryParameters: {
        'page': page,
        'pageSize': pageSize,
        if (keyword != null && keyword.isNotEmpty) 'keyword': keyword,
        if (provider != null && provider.isNotEmpty) 'provider': provider,
        'usableOnly': ?usableOnly,
      },
    );
    return PageResult.fromJson(data ?? const {}, ModelConfigData.fromJson);
  }

  /// 服务商选项（默认 Base URL / 推荐模型）
  static Future<List<ProviderOption>> providers() async {
    final data = await DioClient.get<List<dynamic>>('/ai/model-configs/providers');
    return (data ?? [])
        .whereType<Map<String, dynamic>>()
        .map(ProviderOption.fromJson)
        .toList();
  }

  static Future<ModelConfigData> detail(int id) async {
    final data = await DioClient.get<Map<String, dynamic>>('/ai/model-configs/$id');
    return ModelConfigData.fromJson(data ?? const {});
  }

  static Future<ModelConfigData> create(Map<String, dynamic> params) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/ai/model-configs',
      data: params,
    );
    return ModelConfigData.fromJson(data ?? const {});
  }

  static Future<ModelConfigData> update(int id, Map<String, dynamic> params) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/model-configs/$id',
      data: params,
    );
    return ModelConfigData.fromJson(data ?? const {});
  }

  static Future<void> remove(int id) async {
    await DioClient.delete<void>('/ai/model-configs/$id');
  }
}
