/// 后端统一分页结构（Python AI 服务契约：page/page_size）
class PageResult<T> {
  final List<T> list;
  final int total;
  final int page;
  final int pageSize;

  const PageResult({
    required this.list,
    required this.total,
    required this.page,
    required this.pageSize,
  });

  factory PageResult.fromJson(
    Map<String, dynamic> json,
    T Function(Map<String, dynamic>) fromJson,
  ) {
    return PageResult(
      list: (json['list'] as List? ?? [])
          .whereType<Map<String, dynamic>>()
          .map(fromJson)
          .toList(),
      total: (json['total'] as num?)?.toInt() ?? 0,
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['page_size'] as num?)?.toInt() ?? 0,
    );
  }
}
