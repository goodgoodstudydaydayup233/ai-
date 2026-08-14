import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../core/constants/app_constants.dart';
import '../data/providers/auth_providers.dart';
import '../features/chat/chat_page.dart';
import '../features/chat/chat_session_page.dart';
import '../features/error/forbidden_page.dart';
import '../features/home/home_page.dart';
import '../features/kb/kb_detail_page.dart';
import '../features/kb/kb_edit_page.dart';
import '../features/kb/kb_list_page.dart';
import '../features/kb/kb_search_page.dart';
import '../features/login/login_page.dart';
import '../features/main/main_shell.dart';
import '../features/mine/chat_config_edit_page.dart';
import '../features/mine/chat_config_page.dart';
import '../features/mine/memory_page.dart';
import '../features/mine/mine_page.dart';
import '../features/mine/model_config_edit_page.dart';
import '../features/mine/model_config_page.dart';
import '../features/mine/oper_log_page.dart';
import '../features/mine/stats_page.dart';
import '../features/mine/web_search_page.dart';
import '../features/splash/splash_page.dart';
import 'route_paths.dart';

/// 路由级权限映射：路径前缀 → 所需权限标识
///
/// 与 web-admin 动态路由一致：菜单路径来源于后端 getRouters，
/// 权限标识来源于用户信息 permissions，App 据此做页面级权限管控。
String? _requiredPermission(String location) {
  if (location.startsWith('/chat')) return Permissions.chat;
  if (location.startsWith('/kb') || location.startsWith('/search')) {
    return Permissions.kbList;
  }
  if (location.startsWith('/mine/model')) return Permissions.modelList;
  if (location.startsWith('/mine/memory')) return Permissions.memoryList;
  if (location.startsWith('/mine/chat-config')) return Permissions.chatConfigList;
  if (location.startsWith('/mine/web-search')) return Permissions.webSearchList;
  if (location.startsWith('/mine/stats')) return Permissions.statsList;
  if (location.startsWith('/mine/oper-log')) return Permissions.operLogList;
  return null;
}

/// 全局路由（登录态 + 权限守卫）
///
/// 注意：GoRouter 只创建一次（不能 ref.watch 认证状态重建路由器，
/// 否则每次 state 变化都会重置导航栈、销毁启动页导致无限循环）。
/// redirect 内通过 ref.read 读取最新认证状态。
final routerProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: RoutePaths.splash,
    redirect: (context, state) {
      final auth = ref.read(authControllerProvider);
      final location = state.matchedLocation;

      // 会话恢复完成前只允许停留在启动页
      if (auth.initializing) {
        return location == RoutePaths.splash ? null : RoutePaths.splash;
      }

      // 未登录 → 登录页
      if (!auth.isLoggedIn) {
        return (location == RoutePaths.login || location == RoutePaths.splash)
            ? null
            : RoutePaths.login;
      }

      // 已登录访问登录页/启动页 → 首页
      if (location == RoutePaths.login || location == RoutePaths.splash) {
        return RoutePaths.home;
      }

      // 无权限页放行
      if (location == RoutePaths.forbidden) return null;

      // 页面级权限校验
      final required = _requiredPermission(location);
      if (required != null && !auth.hasPerm(required)) {
        return RoutePaths.forbidden;
      }
      return null;
    },
    routes: [
      GoRoute(
        path: RoutePaths.splash,
        builder: (context, state) => const SplashPage(),
      ),
      GoRoute(
        path: RoutePaths.login,
        builder: (context, state) => const LoginPage(),
      ),
      GoRoute(
        path: RoutePaths.forbidden,
        builder: (context, state) => const ForbiddenPage(),
      ),
      ShellRoute(
        builder: (context, state, child) => MainShell(child: child),
        routes: [
          // 底部 4 Tab（只有 Tab 页显示底部导航，二级页面为顶层路由不显示）
          GoRoute(
            path: RoutePaths.home,
            builder: (context, state) => const HomePage(),
          ),
          GoRoute(
            path: RoutePaths.chat,
            builder: (context, state) => const ChatPage(),
          ),
          GoRoute(
            path: RoutePaths.kb,
            builder: (context, state) => const KbListPage(),
          ),
          GoRoute(
            path: RoutePaths.mine,
            builder: (context, state) => const MinePage(),
          ),
        ],
      ),
      // ===== 二级页面（顶层路由，不显示底部 TabBar）=====
      // 对话
      GoRoute(
        path: RoutePaths.chatSession,
        builder: (context, state) {
          final sessionId = int.tryParse(state.uri.queryParameters['sessionId'] ?? '');
          final configId = int.tryParse(state.uri.queryParameters['configId'] ?? '') ?? 0;
          final modelId = int.tryParse(state.uri.queryParameters['modelId'] ?? '') ?? 0;
          return ChatSessionPage(sessionId: sessionId, configId: configId, modelId: modelId);
        },
      ),
      // 知识库
      GoRoute(
        path: RoutePaths.kbDetail,
        builder: (context, state) =>
            KbDetailPage(kbId: int.parse(state.pathParameters['id']!)),
      ),
      GoRoute(
        path: RoutePaths.kbEdit,
        builder: (context, state) => const KbEditPage(),
      ),
      GoRoute(
        path: RoutePaths.kbEditId,
        builder: (context, state) =>
            KbEditPage(kbId: int.parse(state.pathParameters['id']!)),
      ),
      GoRoute(
        path: RoutePaths.kbSearch,
        builder: (context, state) => KbSearchPage(
          kbId: int.parse(state.pathParameters['id']!),
          kbName: state.uri.queryParameters['name'] ?? '',
        ),
      ),
      // 我的-管理页
      GoRoute(
        path: RoutePaths.modelConfig,
        builder: (context, state) => const ModelConfigPage(),
      ),
      GoRoute(
        path: RoutePaths.modelConfigNew,
        builder: (context, state) => const ModelConfigEditPage(),
      ),
      GoRoute(
        path: RoutePaths.modelConfigEdit,
        builder: (context, state) {
          final id = int.tryParse(state.pathParameters['id'] ?? '');
          return ModelConfigEditPage(modelId: id);
        },
      ),
      GoRoute(
        path: RoutePaths.memory,
        builder: (context, state) => const MemoryPage(),
      ),
      GoRoute(
        path: RoutePaths.chatConfig,
        builder: (context, state) => const ChatConfigPage(),
      ),
      GoRoute(
        path: RoutePaths.chatConfigNew,
        builder: (context, state) => const ChatConfigEditPage(),
      ),
      GoRoute(
        path: RoutePaths.chatConfigEdit,
        builder: (context, state) {
          final id = int.tryParse(state.pathParameters['id'] ?? '');
          return ChatConfigEditPage(configId: id);
        },
      ),
      GoRoute(
        path: RoutePaths.webSearch,
        builder: (context, state) => const WebSearchPage(),
      ),
      GoRoute(
        path: RoutePaths.stats,
        builder: (context, state) => const StatsPage(),
      ),
      GoRoute(
        path: RoutePaths.operLog,
        builder: (context, state) => const OperLogPage(),
      ),
    ],
  );
});
