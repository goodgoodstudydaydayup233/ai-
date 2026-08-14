/// 快照型统计指标
class SnapshotStats {
  final int kbTotal;
  final int kbUser;
  final int kbShared;
  final int documentTotal;
  final int documentSuccess;
  final int documentFailed;
  final int documentParsing;
  final int documentPending;
  final int documentSizeTotal;
  final int modelConfigTotal;
  final int modelConfigUser;
  final int modelConfigShared;
  final int chatConfigTotal;
  final int memoryTotal;
  final int webSearchConfigTotal;
  final int webSearchConfigUser;
  final int webSearchConfigShared;
  final int operLogTotal;

  const SnapshotStats({
    this.kbTotal = 0,
    this.kbUser = 0,
    this.kbShared = 0,
    this.documentTotal = 0,
    this.documentSuccess = 0,
    this.documentFailed = 0,
    this.documentParsing = 0,
    this.documentPending = 0,
    this.documentSizeTotal = 0,
    this.modelConfigTotal = 0,
    this.modelConfigUser = 0,
    this.modelConfigShared = 0,
    this.chatConfigTotal = 0,
    this.memoryTotal = 0,
    this.webSearchConfigTotal = 0,
    this.webSearchConfigUser = 0,
    this.webSearchConfigShared = 0,
    this.operLogTotal = 0,
  });

  factory SnapshotStats.fromJson(Map<String, dynamic> json) => SnapshotStats(
        kbTotal: (json['kb_total'] as num?)?.toInt() ?? 0,
        kbUser: (json['kb_user'] as num?)?.toInt() ?? 0,
        kbShared: (json['kb_shared'] as num?)?.toInt() ?? 0,
        documentTotal: (json['document_total'] as num?)?.toInt() ?? 0,
        documentSuccess: (json['document_success'] as num?)?.toInt() ?? 0,
        documentFailed: (json['document_failed'] as num?)?.toInt() ?? 0,
        documentParsing: (json['document_parsing'] as num?)?.toInt() ?? 0,
        documentPending: (json['document_pending'] as num?)?.toInt() ?? 0,
        documentSizeTotal: (json['document_size_total'] as num?)?.toInt() ?? 0,
        modelConfigTotal: (json['model_config_total'] as num?)?.toInt() ?? 0,
        modelConfigUser: (json['model_config_user'] as num?)?.toInt() ?? 0,
        modelConfigShared: (json['model_config_shared'] as num?)?.toInt() ?? 0,
        chatConfigTotal: (json['chat_config_total'] as num?)?.toInt() ?? 0,
        memoryTotal: (json['memory_total'] as num?)?.toInt() ?? 0,
        webSearchConfigTotal: (json['web_search_config_total'] as num?)?.toInt() ?? 0,
        webSearchConfigUser: (json['web_search_config_user'] as num?)?.toInt() ?? 0,
        webSearchConfigShared: (json['web_search_config_shared'] as num?)?.toInt() ?? 0,
        operLogTotal: (json['oper_log_total'] as num?)?.toInt() ?? 0,
      );
}

/// 事件型统计指标
class EventStats {
  final int chatTotal;
  final int webSearchTotal;
  final int kbSearchTotal;

  const EventStats({this.chatTotal = 0, this.webSearchTotal = 0, this.kbSearchTotal = 0});

  factory EventStats.fromJson(Map<String, dynamic> json) => EventStats(
        chatTotal: (json['chat_total'] as num?)?.toInt() ?? 0,
        webSearchTotal: (json['web_search_total'] as num?)?.toInt() ?? 0,
        kbSearchTotal: (json['kb_search_total'] as num?)?.toInt() ?? 0,
      );
}

/// 统计总览
class StatsSummaryData {
  final String scope;
  final SnapshotStats snapshot;
  final EventStats event;

  const StatsSummaryData({
    this.scope = 'user',
    this.snapshot = const SnapshotStats(),
    this.event = const EventStats(),
  });

  factory StatsSummaryData.fromJson(Map<String, dynamic> json) => StatsSummaryData(
        scope: json['scope'] as String? ?? 'user',
        snapshot: json['snapshot'] is Map<String, dynamic>
            ? SnapshotStats.fromJson(json['snapshot'] as Map<String, dynamic>)
            : const SnapshotStats(),
        event: json['event'] is Map<String, dynamic>
            ? EventStats.fromJson(json['event'] as Map<String, dynamic>)
            : const EventStats(),
      );
}

/// 趋势点
class TrendPoint {
  final String date;
  final int count;

  const TrendPoint({required this.date, required this.count});

  factory TrendPoint.fromJson(Map<String, dynamic> json) => TrendPoint(
        date: json['date'] as String? ?? '',
        count: (json['count'] as num?)?.toInt() ?? 0,
      );
}

/// 事件指标趋势
class StatsTrendData {
  final String metric;
  final int days;
  final String scope;
  final List<TrendPoint> list;

  const StatsTrendData({
    this.metric = '',
    this.days = 7,
    this.scope = 'user',
    this.list = const [],
  });

  factory StatsTrendData.fromJson(Map<String, dynamic> json) => StatsTrendData(
        metric: json['metric'] as String? ?? '',
        days: (json['days'] as num?)?.toInt() ?? 7,
        scope: json['scope'] as String? ?? 'user',
        list: (json['list'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(TrendPoint.fromJson)
                .toList() ??
            const [],
      );
}

/// 事件指标标识
class EventMetric {
  EventMetric._();
  static const String chat = 'chat';
  static const String webSearch = 'web_search';
  static const String kbSearch = 'kb_search';
}
