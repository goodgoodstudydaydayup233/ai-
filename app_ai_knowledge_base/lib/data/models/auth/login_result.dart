/// 登录结果（Token 对）
class LoginResult {
  final String accessToken;
  final String refreshToken;

  const LoginResult({required this.accessToken, required this.refreshToken});

  factory LoginResult.fromJson(Map<String, dynamic> json) => LoginResult(
        accessToken: json['accessToken'] as String? ?? '',
        refreshToken: json['refreshToken'] as String? ?? '',
      );
}

/// 验证码数据（后端配置关闭时返回 null）
class CaptchaData {
  final String? image;
  final String? key;

  const CaptchaData({this.image, this.key});

  factory CaptchaData.fromJson(Map<String, dynamic> json) => CaptchaData(
        image: json['image'] as String?,
        key: json['key'] as String?,
      );
}
