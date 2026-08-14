import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/constants/app_constants.dart';
import '../../data/providers/auth_providers.dart';
import '../../router/route_paths.dart';

class _NavItem {
  final String path;
  final String label;
  final IconData icon;
  final IconData activeIcon;

  const _NavItem({
    required this.path,
    required this.label,
    required this.icon,
    required this.activeIcon,
  });
}

/// 主框架：底部 4 Tab（按权限动态显隐）
///
/// - 首页 / 我的：始终可见
/// - 对话：需要 ai:chat:chat
/// - 知识库：需要 ai:kb:list
class MainShell extends ConsumerStatefulWidget {
  final Widget child;

  const MainShell({super.key, required this.child});

  @override
  ConsumerState<MainShell> createState() => _MainShellState();
}

class _MainShellState extends ConsumerState<MainShell> {
  int _selectedIndex = 0;

  List<_NavItem> _buildTabs() {
    final auth = ref.watch(authControllerProvider);
    return [
      const _NavItem(
        path: RoutePaths.home,
        label: '首页',
        icon: Icons.home_outlined,
        activeIcon: Icons.home,
      ),
      if (auth.hasPerm(Permissions.chat))
        const _NavItem(
          path: RoutePaths.chat,
          label: '对话',
          icon: Icons.chat_bubble_outline,
          activeIcon: Icons.chat_bubble,
        ),
      if (auth.hasPerm(Permissions.kbList))
        const _NavItem(
          path: RoutePaths.kb,
          label: '知识库',
          icon: Icons.folder_outlined,
          activeIcon: Icons.folder,
        ),
      const _NavItem(
        path: RoutePaths.mine,
        label: '我的',
        icon: Icons.person_outline,
        activeIcon: Icons.person,
      ),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final tabs = _buildTabs();
    final location = GoRouterState.of(context).uri.path;
    final index = tabs.indexWhere(
      (t) => location == t.path || location.startsWith('${t.path}/'),
    );
    if (index != -1 && index != _selectedIndex) {
      _selectedIndex = index;
    }
    return Scaffold(
      body: widget.child,
      bottomNavigationBar: NavigationBar(
        selectedIndex: _selectedIndex,
        onDestinationSelected: (i) {
          setState(() => _selectedIndex = i);
          context.go(tabs[i].path);
        },
        destinations: [
          for (final t in tabs)
            NavigationDestination(
              icon: Icon(t.icon),
              selectedIcon: Icon(t.activeIcon),
              label: t.label,
            ),
        ],
      ),
    );
  }
}
