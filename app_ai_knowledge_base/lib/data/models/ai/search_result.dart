/// 检索命中结果项
class SearchHit {
  final int docId;
  final String fileName;
  final int chunkIndex;
  final String content;
  final double distance;
  final int kbId;

  const SearchHit({
    required this.docId,
    required this.fileName,
    this.chunkIndex = 0,
    this.content = '',
    this.distance = 0,
    this.kbId = 0,
  });

  factory SearchHit.fromJson(Map<String, dynamic> json) => SearchHit(
        docId: (json['doc_id'] as num?)?.toInt() ?? 0,
        fileName: json['file_name'] as String? ?? '',
        chunkIndex: (json['chunk_index'] as num?)?.toInt() ?? 0,
        content: json['content'] as String? ?? '',
        distance: (json['distance'] as num?)?.toDouble() ?? 0,
        kbId: (json['kb_id'] as num?)?.toInt() ?? 0,
      );
}

/// 检索结果
class SearchResultData {
  final List<SearchHit> list;

  const SearchResultData({this.list = const []});

  factory SearchResultData.fromJson(Map<String, dynamic> json) => SearchResultData(
        list: (json['list'] as List?)
                ?.whereType<Map<String, dynamic>>()
                .map(SearchHit.fromJson)
                .toList() ??
            const [],
      );
}
