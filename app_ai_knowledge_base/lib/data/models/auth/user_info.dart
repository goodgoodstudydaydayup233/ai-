/// 当前用户信息
class UserInfo {
  final int id;
  final String username;
  final String? nickname;
  final String? avatar;
  final String? email;
  final String? phone;
  final String? sex;
  final List<String> roles;
  final List<String> permissions;
  final String? createdAt;
  final String? lastLoginAt;

  const UserInfo({
    required this.id,
    required this.username,
    this.nickname,
    this.avatar,
    this.email,
    this.phone,
    this.sex,
    this.roles = const [],
    this.permissions = const [],
    this.createdAt,
    this.lastLoginAt,
  });

  factory UserInfo.fromJson(Map<String, dynamic> json) => UserInfo(
        id: (json['id'] as num?)?.toInt() ?? 0,
        username: json['username'] as String? ?? '',
        nickname: json['nickname'] as String?,
        avatar: json['avatar'] as String?,
        email: json['email'] as String?,
        phone: json['phone'] as String?,
        sex: json['sex'] as String?,
        roles: (json['roles'] as List?)?.whereType<String>().toList() ?? const [],
        permissions:
            (json['permissions'] as List?)?.whereType<String>().toList() ?? const [],
        createdAt: json['createdAt'] as String?,
        lastLoginAt: json['lastLoginAt'] as String?,
      );

  String get displayName => (nickname != null && nickname!.isNotEmpty) ? nickname! : username;
}
