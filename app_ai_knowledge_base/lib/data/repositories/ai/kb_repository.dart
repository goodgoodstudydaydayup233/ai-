import '../../../core/network/dio_client.dart';
import '../../../core/network/token_holder.dart';
import '../../models/ai/kb.dart';
import '../../models/ai/kb_document.dart';
import '../../models/ai/search_result.dart';
import '../../models/page_result.dart';

/// 知识库模块 API（Node 网关 /ai/kb 透传 Python AI 服务）
class KbRepository {
  KbRepository._();

  /// 知识库分页列表
  static Future<PageResult<Kb>> list({int page = 1, int pageSize = 10}) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/kb',
      queryParameters: {'page': page, 'pageSize': pageSize},
    );
    return PageResult.fromJson(data ?? const {}, Kb.fromJson);
  }

  /// 创建知识库
  static Future<Kb> create({
    required String name,
    String? description,
    String? vectorBackend,
    String? scope,
  }) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/ai/kb',
      data: {
        'name': name,
        if (description != null && description.isNotEmpty) 'description': description,
        if (vectorBackend != null) 'vector_backend': vectorBackend,
        if (scope != null) 'scope': scope,
      },
    );
    return Kb.fromJson(data ?? const {});
  }

  /// 知识库详情
  static Future<Kb> detail(int id) async {
    final data = await DioClient.get<Map<String, dynamic>>('/ai/kb/$id');
    return Kb.fromJson(data ?? const {});
  }

  /// 更新知识库
  static Future<Kb> update(int id, {String? name, String? description}) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/kb/$id',
      data: {
        if (name != null) 'name': name,
        if (description != null) 'description': description,
      },
    );
    return Kb.fromJson(data ?? const {});
  }

  /// 删除知识库（级联清理）
  static Future<void> delete(int id) async {
    await DioClient.delete<void>('/ai/kb/$id');
  }

  /// 向量库后端可用性探测
  static Future<VectorBackendsData> vectorBackends() async {
    final data = await DioClient.get<Map<String, dynamic>>('/ai/kb/vector-backends');
    return VectorBackendsData.fromJson(data ?? const {});
  }

  /// 文档分页列表
  static Future<PageResult<KbDocument>> documents(
    int kbId, {
    int page = 1,
    int pageSize = 20,
  }) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/ai/kb/$kbId/documents',
      queryParameters: {'page': page, 'pageSize': pageSize},
    );
    return PageResult.fromJson(data ?? const {}, KbDocument.fromJson);
  }

  /// 上传文档
  static Future<KbDocument> uploadDocument(int kbId, UploadFileData file) async {
    final data = await DioClient.upload<Map<String, dynamic>>(
      '/ai/kb/$kbId/documents',
      file: file,
    );
    return KbDocument.fromJson(data ?? const {});
  }

  /// 删除文档
  static Future<void> deleteDocument(int docId) async {
    await DioClient.delete<void>('/ai/kb/documents/$docId');
  }

  /// 重命名文档
  static Future<KbDocument> renameDocument(int docId, String fileName) async {
    final data = await DioClient.put<Map<String, dynamic>>(
      '/ai/kb/documents/$docId/rename',
      data: {'file_name': fileName},
    );
    return KbDocument.fromJson(data ?? const {});
  }

  /// 知识库内向量检索
  static Future<SearchResultData> search(
    int kbId, {
    required String query,
    int? topK,
  }) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/ai/kb/$kbId/documents/search',
      data: {
        'query': query,
        if (topK != null) 'top_k': topK,
      },
    );
    return SearchResultData.fromJson(data ?? const {});
  }

  /// 下载文档（字节流）
  static Future<List<int>> downloadDocument(int docId) =>
      DioClient.downloadBytes('/ai/kb/documents/$docId/download');
}
