import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/constants/app_constants.dart';
import '../../core/utils/format.dart';
import '../../data/providers/auth_providers.dart';
import '../../router/route_paths.dart';
import '../../shared/widgets/app_dialogs.dart';

/// 个人中心
class MinePage extends ConsumerWidget {
  const MinePage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authControllerProvider);
    final user = auth.userInfo;

    return Scaffold(
      appBar: AppBar(title: const Text('我的')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // 用户信息卡
          Container(
            padding: const EdgeInsets.all(18),
            decoration: BoxDecoration(
              color: Colors.white,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: Colors.grey.shade200),
            ),
            child: Row(
              children: [
                CircleAvatar(
                  radius: 28,
                  backgroundColor: Theme.of(context).colorScheme.primary.withValues(alpha: 0.12),
                  child: Text(
                    user?.username.isNotEmpty == true ? user!.username[0].toUpperCase() : '?',
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.primary,
                      fontSize: 22,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        user?.displayName ?? '-',
                        style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        '@${user?.username ?? '-'}',
                        style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
                      ),
                      const SizedBox(height: 4),
                      Wrap(
                        spacing: 6,
                        children: [
                          if (auth.isSuperAdmin)
                            const _RoleTag('超级管理员', Color(0xFFD3445C)),
                          if (!auth.isSuperAdmin)
                            for (final role in user?.roles ?? const <String>[])
                              _RoleTag(role, const Color(0xFF4F6EF7)),
                        ],
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 20),
          // 功能列表
          Text('功能管理', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: Colors.grey.shade800)),
          const SizedBox(height: 10),
          _buildMenuCard(context, ref, [
            _Menu(
              'AI 助手配置',
              Icons.smart_toy_outlined,
              const Color(0xFF7C5CFC),
              RoutePaths.chatConfig,
              Permissions.chatConfigList,
            ),
            _Menu(
              '模型配置',
              Icons.memory_outlined,
              const Color(0xFF0B8BC4),
              RoutePaths.modelConfig,
              Permissions.modelList,
            ),
            _Menu(
              '长期记忆',
              Icons.psychology_outlined,
              const Color(0xFFE0A400),
              RoutePaths.memory,
              Permissions.memoryList,
            ),
            _Menu(
              '联网搜索配置',
              Icons.public,
              const Color(0xFF3A8BFF),
              RoutePaths.webSearch,
              Permissions.webSearchList,
            ),
            _Menu(
              '统计看板',
              Icons.insert_chart_outlined,
              const Color(0xFFD3445C),
              RoutePaths.stats,
              Permissions.statsList,
            ),
            _Menu(
              '操作日志',
              Icons.history,
              const Color(0xFF6B7280),
              RoutePaths.operLog,
              Permissions.operLogList,
            ),
          ]),
          const SizedBox(height: 20),
          // 退出登录
          OutlinedButton(
            onPressed: () => _confirmLogout(context, ref),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size.fromHeight(46),
              foregroundColor: Theme.of(context).colorScheme.error,
              side: BorderSide(color: Theme.of(context).colorScheme.error.withValues(alpha: 0.5)),
            ),
            child: const Text('退出登录'),
          ),
          const SizedBox(height: 8),
          Text(
            '登录时间：${formatDate(user?.lastLoginAt)}',
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 11, color: Colors.grey.shade400),
          ),
        ],
      ),
    );
  }

  Widget _buildMenuCard(BuildContext context, WidgetRef ref, List<_Menu> menus) {
    return Container(
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(14),
        border: Border.all(color: Colors.grey.shade200),
      ),
      child: Column(
        children: [
          for (var i = 0; i < menus.length; i++)
            if (ref.read(authControllerProvider).hasPerm(menus[i].perm))
              _buildMenuTile(context, menus[i], showDivider: i > 0),
        ],
      ),
    );
  }

  Widget _buildMenuTile(BuildContext context, _Menu menu, {bool showDivider = false}) {
    return Column(
      children: [
        if (showDivider) Divider(height: 1, color: Colors.grey.shade100),
        ListTile(
          leading: Icon(menu.icon, color: menu.color),
          title: Text(menu.label),
          trailing: const Icon(Icons.chevron_right, color: Colors.grey),
          onTap: () => context.push(menu.path),
        ),
      ],
    );
  }

  Future<void> _confirmLogout(BuildContext context, WidgetRef ref) async {
    final ok = await showConfirmDialog(context, title: '退出登录', message: '确定要退出当前账号吗？');
    if (!ok) return;
    await ref.read(authControllerProvider.notifier).logout();
    if (context.mounted) context.go(RoutePaths.login);
  }
}

class _Menu {
  final String label;
  final IconData icon;
  final Color color;
  final String path;
  final String perm;

  const _Menu(this.label, this.icon, this.color, this.path, this.perm);
}

class _RoleTag extends StatelessWidget {
  final String text;
  final Color color;

  const _RoleTag(this.text, this.color);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.1),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Text(text, style: TextStyle(fontSize: 10, color: color)),
    );
  }
}
