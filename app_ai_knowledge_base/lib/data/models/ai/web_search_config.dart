/// 联网搜索配置
class WebSearchConfigData {
  final int id;

  /// 服务商：bocha / tavily
  final String provider;

  /// 作用域：user / shared
  final String scope;
  final String apiKey;
  final String? baseUrl;
  final int count;
  final String freshness;
  final String status;
  final String? remark;
  final String createdAt;
  final String updatedAt;

  const WebSearchConfigData({
    required this.id,
    required this.provider,
    this.scope = 'user',
    this.apiKey = '',
    this.baseUrl,
    this.count = 5,
    this.freshness = 'noLimit',
    this.status = '0',
    this.remark,
    this.createdAt = '',
    this.updatedAt = '',
  });

  factory WebSearchConfigData.fromJson(Map<String, dynamic> json) => WebSearchConfigData(
        id: (json['id'] as num?)?.toInt() ?? 0,
        provider: json['provider'] as String? ?? '',
        scope: json['scope'] as String? ?? 'user',
        apiKey: json['api_key'] as String? ?? '',
        baseUrl: json['base_url'] as String?,
        count: (json['count'] as num?)?.toInt() ?? 5,
        freshness: json['freshness'] as String? ?? 'noLimit',
        status: json['status'] as String? ?? '0',
        remark: json['remark'] as String?,
        createdAt: json['created_at'] as String? ?? '',
        updatedAt: json['updated_at'] as String? ?? '',
      );
}

/// 联网搜索用户偏好（共享回退开关）
class WebSearchPrefData {
  final bool useShared;

  const WebSearchPrefData({this.useShared = true});

  factory WebSearchPrefData.fromJson(Map<String, dynamic> json) =>
      WebSearchPrefData(useShared: json['use_shared'] != false);
}

/// 服务商展示选项
class WebSearchProviderOption {
  final String value;
  final String label;
  final String keyPrefix;

  const WebSearchProviderOption({
    required this.value,
    required this.label,
    required this.keyPrefix,
  });

  static const List<WebSearchProviderOption> all = [
    WebSearchProviderOption(value: 'bocha', label: '博查 Bocha', keyPrefix: 'bocha-'),
    WebSearchProviderOption(value: 'tavily', label: 'Tavily', keyPrefix: 'tvly-'),
  ];
}

/// 时间过滤选项
class FreshnessOption {
  final String value;
  final String label;

  const FreshnessOption(this.value, this.label);

  static const List<FreshnessOption> bocha = [
    FreshnessOption('noLimit', '不限时间'),
    FreshnessOption('oneDay', '一天内'),
    FreshnessOption('oneWeek', '一周内'),
    FreshnessOption('oneMonth', '一月内'),
    FreshnessOption('oneYear', '一年内'),
  ];

  static const List<FreshnessOption> tavily = [
    FreshnessOption('noLimit', '不限时间'),
    FreshnessOption('day', '一天内'),
    FreshnessOption('week', '一周内'),
    FreshnessOption('month', '一月内'),
    FreshnessOption('year', '一年内'),
  ];

  static List<FreshnessOption> of(String provider) =>
      provider == 'tavily' ? tavily : bocha;

  static String labelOf(String provider, String? value) {
    final item = of(provider).where((e) => e.value == value);
    return item.isEmpty ? '不限时间' : item.first.label;
  }
}
