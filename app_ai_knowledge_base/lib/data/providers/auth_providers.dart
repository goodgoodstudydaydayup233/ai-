import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/constants/app_constants.dart';
import '../../core/network/api_exception.dart';
import '../../core/network/token_holder.dart';
import '../../core/storage/secure_storage.dart';
import '../../data/models/auth/login_result.dart';
import '../../data/models/auth/router_info.dart';
import '../../data/models/auth/user_info.dart';
import '../../data/repositories/auth_repository.dart';

/// 认证状态
class AuthState {
  final String? accessToken;
  final String? refreshToken;
  final UserInfo? userInfo;
  final List<RouterInfo> routers;

  /// 启动恢复会话中
  final bool initializing;

  /// 登录请求中
  final bool loading;

  const AuthState({
    this.accessToken,
    this.refreshToken,
    this.userInfo,
    this.routers = const [],
    this.initializing = true,
    this.loading = false,
  });

  /// 初始态（未登录）
  const AuthState.initial()
      : accessToken = null,
        refreshToken = null,
        userInfo = null,
        routers = const [],
        initializing = false,
        loading = false;

  bool get isLoggedIn => accessToken != null && accessToken!.isNotEmpty;

  /// 是否超级管理员（后端跳过权限校验）
  bool get isSuperAdmin => userInfo?.username == 'admin';

  Set<String> get _permissions => userInfo?.permissions.toSet() ?? const {};

  /// 是否拥有指定权限标识
  bool hasPerm(String perm) => isSuperAdmin || _permissions.contains(perm);

  /// 菜单路径集合（由 getRouters 树展开）
  Set<String> get menuPaths {
    final result = <String>{};
    void walk(List<RouterInfo> list) {
      for (final r in list) {
        if (r.path.isNotEmpty) result.add(r.path);
        if (r.children.isNotEmpty) walk(r.children);
      }
    }

    walk(routers);
    return result;
  }

  /// 是否拥有指定菜单路径
  bool hasMenu(String path) => isSuperAdmin || menuPaths.contains(path);

  AuthState copyWith({
    String? accessToken,
    String? refreshToken,
    UserInfo? userInfo,
    List<RouterInfo>? routers,
    bool? initializing,
    bool? loading,
  }) =>
      AuthState(
        accessToken: accessToken ?? this.accessToken,
        refreshToken: refreshToken ?? this.refreshToken,
        userInfo: userInfo ?? this.userInfo,
        routers: routers ?? this.routers,
        initializing: initializing ?? this.initializing,
        loading: loading ?? this.loading,
      );
}

/// 认证控制器（全局唯一，keepAlive）
final authControllerProvider =
    NotifierProvider<AuthNotifier, AuthState>(AuthNotifier.new);

class AuthNotifier extends Notifier<AuthState> {
  @override
  AuthState build() {
    // 全局状态，常驻内存
    ref.keepAlive();
    TokenHolder.onTokenInvalid = () {
      // 刷新失败 → 强制登出（异步触发）
      Future.microtask(logout);
    };
    return const AuthState();
  }

  /// 启动时恢复会话
  Future<void> bootstrap() async {
    state = state.copyWith(initializing: true);
    try {
      final access = await SecureStorage.read(StorageKeys.accessToken);
      final refresh = await SecureStorage.read(StorageKeys.refreshToken);
      if (access == null || access.isEmpty) {
        state = const AuthState.initial();
        return;
      }
      TokenHolder.accessToken = access;
      TokenHolder.refreshToken = refresh;
      state = state.copyWith(accessToken: access, refreshToken: refresh, initializing: false);
      try {
        await _loadProfile();
      } on ApiException {
        // 本地 Token 可能已过期，尝试刷新一次
        try {
          final newAccess = await _refresh();
          if (newAccess != null && newAccess.isNotEmpty) {
            await _loadProfile();
          } else {
            await logout();
          }
        } catch (_) {
          await logout();
        }
      }
    } catch (_) {
      // 存储不可用等异常 → 按未登录处理，避免卡在启动页
      state = const AuthState.initial();
    }
  }

  /// 登录
  Future<void> login({
    required String username,
    required String password,
    String? captcha,
    String? captchaKey,
  }) async {
    state = state.copyWith(loading: true);
    try {
      final result = await AuthRepository.login(
        username: username,
        password: password,
        captcha: captcha,
        captchaKey: captchaKey,
      );
      await _saveTokens(result);
      await _loadProfile();
      state = state.copyWith(loading: false);
    } on ApiException {
      state = state.copyWith(loading: false);
      rethrow;
    }
  }

  /// 登出
  Future<void> logout() async {
    try {
      await AuthRepository.logout();
    } catch (_) {
      // 忽略登出接口失败，本地必须清除
    }
    TokenHolder.accessToken = null;
    TokenHolder.refreshToken = null;
    await SecureStorage.delete(StorageKeys.accessToken);
    await SecureStorage.delete(StorageKeys.refreshToken);
    state = const AuthState.initial();
  }

  Future<void> _saveTokens(LoginResult result) async {
    TokenHolder.accessToken = result.accessToken;
    TokenHolder.refreshToken = result.refreshToken;
    await SecureStorage.write(StorageKeys.accessToken, result.accessToken);
    await SecureStorage.write(StorageKeys.refreshToken, result.refreshToken);
    state = state.copyWith(accessToken: result.accessToken, refreshToken: result.refreshToken);
  }

  Future<void> _loadProfile() async {
    final infoFuture = AuthRepository.getUserInfo();
    final routesFuture = AuthRepository.getRouters();
    final info = await infoFuture;
    final routes = await routesFuture;
    state = state.copyWith(userInfo: info, routers: routes);
  }

  Future<String?> _refresh() async {
    final rt = state.refreshToken;
    if (rt == null || rt.isEmpty) return null;
    final result = await AuthRepository.refresh(rt);
    await _saveTokens(result);
    return result.accessToken;
  }
}
