import '../../core/network/dio_client.dart';
import '../models/auth/login_result.dart';
import '../models/auth/router_info.dart';
import '../models/auth/user_info.dart';

/// 认证 / 用户 / 菜单 API
class AuthRepository {
  AuthRepository._();

  /// 登录（验证码可选）
  static Future<LoginResult> login({
    required String username,
    required String password,
    String? captcha,
    String? captchaKey,
  }) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/auth/login',
      data: {
        'username': username,
        'password': password,
        if (captcha != null && captcha.isNotEmpty) 'captcha': captcha,
        if (captchaKey != null && captchaKey.isNotEmpty) 'captchaKey': captchaKey,
      },
    );
    return LoginResult.fromJson(data ?? const {});
  }

  /// 获取验证码（后端关闭时返回 null）
  static Future<CaptchaData?> getCaptcha() async {
    final data = await DioClient.get<Map<String, dynamic>>('/captcha');
    if (data == null) return null;
    return CaptchaData.fromJson(data);
  }

  /// 刷新 Token
  static Future<LoginResult> refresh(String refreshToken) async {
    final data = await DioClient.post<Map<String, dynamic>>(
      '/auth/refresh',
      data: {'refreshToken': refreshToken},
    );
    return LoginResult.fromJson(data ?? const {});
  }

  /// 登出
  static Future<void> logout() async {
    await DioClient.post<void>('/auth/logout');
  }

  /// 当前用户信息（含角色 / 权限标识）
  static Future<UserInfo> getUserInfo() async {
    final data = await DioClient.get<Map<String, dynamic>>('/auth/userInfo');
    return UserInfo.fromJson(data ?? const {});
  }

  /// 当前用户可见路由菜单树
  static Future<List<RouterInfo>> getRouters() async {
    final data = await DioClient.get<List<dynamic>>('/auth/getRouters');
    return (data ?? [])
        .whereType<Map<String, dynamic>>()
        .map(RouterInfo.fromJson)
        .toList();
  }
}
