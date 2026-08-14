/// 模型配置数据
class ModelConfigData {
  final int id;
  final String name;
  final String provider;
  final String modelName;

  /// 归属用户 ID（共享级为创建者）
  final String userId;

  /// 所属用户名（网关列表接口按 user_id 注入，列表展示用）
  final String? username;

  /// 作用域：user-用户级 / shared-共享级
  final String scope;

  /// API Key 掩码（不可还原）
  final String apiKey;
  final String? baseUrl;
  final bool isDefault;

  /// 状态：0-启用 1-停用
  final String status;

  /// 是否支持图片输入（多模态）
  final bool supportImage;
  final String? remark;
  final String createdAt;
  final String updatedAt;

  const ModelConfigData({
    required this.id,
    required this.name,
    this.provider = 'openai',
    this.modelName = '',
    this.userId = '',
    this.username,
    this.scope = 'user',
    this.apiKey = '',
    this.baseUrl,
    this.isDefault = false,
    this.status = '0',
    this.supportImage = false,
    this.remark,
    this.createdAt = '',
    this.updatedAt = '',
  });

  factory ModelConfigData.fromJson(Map<String, dynamic> json) => ModelConfigData(
        id: (json['id'] as num?)?.toInt() ?? 0,
        name: json['name'] as String? ?? '',
        provider: json['provider'] as String? ?? 'openai',
        modelName: json['model_name'] as String? ?? '',
        userId: json['user_id'] as String? ?? '',
        username: json['username'] as String?,
        scope: json['scope'] as String? ?? 'user',
        apiKey: json['api_key'] as String? ?? '',
        baseUrl: json['base_url'] as String?,
        isDefault: json['is_default'] == true,
        status: json['status'] as String? ?? '0',
        supportImage: json['support_image'] == true,
        remark: json['remark'] as String?,
        createdAt: json['created_at'] as String? ?? '',
        updatedAt: json['updated_at'] as String? ?? '',
      );
}

/// 服务商选项（默认 Base URL / 推荐模型）
class ProviderOption {
  final String value;
  final String label;
  final String defaultBaseUrl;
  final List<String> defaultModels;

  const ProviderOption({
    required this.value,
    required this.label,
    this.defaultBaseUrl = '',
    this.defaultModels = const [],
  });

  factory ProviderOption.fromJson(Map<String, dynamic> json) => ProviderOption(
        value: json['value'] as String? ?? '',
        label: json['label'] as String? ?? '',
        defaultBaseUrl: json['default_base_url'] as String? ?? '',
        defaultModels:
            (json['default_models'] as List?)?.whereType<String>().toList() ?? const [],
      );
}
