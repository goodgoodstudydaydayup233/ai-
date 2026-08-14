import '../../core/network/dio_client.dart';

/// 系统用户简项（超管会话列表筛选用）
class SysUserItem {
  final int id;
  final String username;

  const SysUserItem({required this.id, required this.username});

  factory SysUserItem.fromJson(Map<String, dynamic> json) => SysUserItem(
        id: (json['id'] as num?)?.toInt() ?? 0,
        username: json['username'] as String? ?? '',
      );
}

/// 用户管理 API（GET /user，仅超管具备 system:user:list 权限）
class UserRepository {
  UserRepository._();

  /// 用户分页列表（会话页超管筛选数据源）
  static Future<List<SysUserItem>> list({int page = 1, int pageSize = 100}) async {
    final data = await DioClient.get<Map<String, dynamic>>(
      '/user',
      queryParameters: {'page': page, 'pageSize': pageSize},
    );
    return (data?['list'] as List? ?? [])
        .whereType<Map<String, dynamic>>()
        .map(SysUserItem.fromJson)
        .toList();
  }
}
