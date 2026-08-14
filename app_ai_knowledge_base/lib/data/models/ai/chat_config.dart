/// AI 配置（AI 助手）数据
class ChatConfigData {
  final int id;
  /// 归属用户 ID（网关透传；管理员视角区分不同用户配置）
  final String userId;
  /// 所属用户名（网关列表接口按 user_id 注入）
  final String? username;
  final String name;
  final String systemPrompt;
  final int memoryRounds;
  final List<int> kbIds;
  final List<String> kbNames;
  final bool hasLongMemory;
  final int memoryExtractInterval;
  final bool memoryIsolated;
  final int memoryRetentionDays;
  final String memoryVectorBackend;
  final int kbTopK;
  final bool kbExpansion;
  final int kbExpansionTimes;
  final bool kbCitations;
  final int memoryTopK;
  final bool memoryExpansion;
  final int memoryExpansionTimes;
  final bool webSearch;
  final int? webTopK;
  final bool showThinking;
  final bool webCitations;
  final bool webErrorFeedback;
  final String? greeting;
  final double temperature;
  final int maxTokens;
  final bool isDefault;
  final String status;
  final String? remark;
  final String createdAt;
  final String updatedAt;

  const ChatConfigData({
    required this.id,
    this.userId = '',
    this.username,
    required this.name,
    this.systemPrompt = '',
    this.memoryRounds = 0,
    this.kbIds = const [],
    this.kbNames = const [],
    this.hasLongMemory = false,
    this.memoryExtractInterval = 60,
    this.memoryIsolated = false,
    this.memoryRetentionDays = 30,
    this.memoryVectorBackend = 'auto',
    this.kbTopK = 5,
    this.kbExpansion = false,
    this.kbExpansionTimes = 1,
    this.kbCitations = false,
    this.memoryTopK = 3,
    this.memoryExpansion = false,
    this.memoryExpansionTimes = 1,
    this.webSearch = false,
    this.webTopK,
    this.showThinking = false,
    this.webCitations = false,
    this.webErrorFeedback = false,
    this.greeting,
    this.temperature = 0.7,
    this.maxTokens = 2048,
    this.isDefault = false,
    this.status = '0',
    this.remark,
    this.createdAt = '',
    this.updatedAt = '',
  });

  factory ChatConfigData.fromJson(Map<String, dynamic> json) => ChatConfigData(
        id: (json['id'] as num?)?.toInt() ?? 0,
        userId: json['user_id'] as String? ?? '',
        username: json['username'] as String?,
        name: json['name'] as String? ?? '',
        systemPrompt: json['system_prompt'] as String? ?? '',
        memoryRounds: (json['memory_rounds'] as num?)?.toInt() ?? 0,
        kbIds: (json['kb_ids'] as List?)?.whereType<num>().map((e) => e.toInt()).toList() ?? const [],
        kbNames: (json['kb_names'] as List?)?.whereType<String>().toList() ?? const [],
        hasLongMemory: json['has_long_memory'] == true,
        memoryExtractInterval: (json['memory_extract_interval'] as num?)?.toInt() ?? 60,
        memoryIsolated: json['memory_isolated'] == true,
        memoryRetentionDays: (json['memory_retention_days'] as num?)?.toInt() ?? 30,
        memoryVectorBackend: json['memory_vector_backend'] as String? ?? 'auto',
        kbTopK: (json['kb_top_k'] as num?)?.toInt() ?? 5,
        kbExpansion: json['kb_expansion'] == true,
        kbExpansionTimes: (json['kb_expansion_times'] as num?)?.toInt() ?? 1,
        kbCitations: json['kb_citations'] == true,
        memoryTopK: (json['memory_top_k'] as num?)?.toInt() ?? 3,
        memoryExpansion: json['memory_expansion'] == true,
        memoryExpansionTimes: (json['memory_expansion_times'] as num?)?.toInt() ?? 1,
        webSearch: json['web_search'] == true,
        webTopK: (json['web_top_k'] as num?)?.toInt(),
        showThinking: json['show_thinking'] == true,
        webCitations: json['web_citations'] == true,
        webErrorFeedback: json['web_error_feedback'] == true,
        greeting: json['greeting'] as String?,
        temperature: (json['temperature'] as num?)?.toDouble() ?? 0.7,
        maxTokens: (json['max_tokens'] as num?)?.toInt() ?? 2048,
        isDefault: json['is_default'] == true,
        status: json['status'] as String? ?? '0',
        remark: json['remark'] as String?,
        createdAt: json['created_at'] as String? ?? '',
        updatedAt: json['updated_at'] as String? ?? '',
      );

  /// 创建 / 更新参数
  Map<String, dynamic> toParams() => {
        'name': name,
        'system_prompt': systemPrompt,
        'memory_rounds': memoryRounds,
        'kb_ids': kbIds,
        'has_long_memory': hasLongMemory,
        'memory_extract_interval': memoryExtractInterval,
        'memory_isolated': memoryIsolated,
        'memory_retention_days': memoryRetentionDays,
        'kb_top_k': kbTopK,
        'kb_expansion': kbExpansion,
        'kb_expansion_times': kbExpansionTimes,
        'kb_citations': kbCitations,
        'memory_top_k': memoryTopK,
        'memory_expansion': memoryExpansion,
        'memory_expansion_times': memoryExpansionTimes,
        'web_search': webSearch,
        'web_top_k': webTopK,
        'show_thinking': showThinking,
        'web_citations': webCitations,
        'web_error_feedback': webErrorFeedback,
        'greeting': greeting,
        'temperature': temperature,
        'max_tokens': maxTokens,
        'is_default': isDefault,
        'status': status,
        'remark': remark,
      };
}
