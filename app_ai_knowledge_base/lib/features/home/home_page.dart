import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/constants/app_constants.dart';
import '../../data/models/ai/stats.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/stats_repository.dart';
import '../../router/route_paths.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 首页统计（无权限时返回 null）
final homeStatsProvider = FutureProvider<StatsSummaryData?>((ref) async {
  final auth = ref.watch(authControllerProvider);
  if (!auth.hasPerm(Permissions.statsList)) return null;
  return StatsRepository.summary();
});

class _Entry {
  final String label;
  final IconData icon;
  final Color color;
  final String path;
  final String perm;

  const _Entry(this.label, this.icon, this.color, this.path, this.perm);
}

/// 首页 / 工作台
class HomePage extends ConsumerWidget {
  const HomePage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authControllerProvider);
    final user = auth.userInfo;
    final statsAsync = ref.watch(homeStatsProvider);
    final scheme = Theme.of(context).colorScheme;

    final entries = <_Entry>[
      const _Entry('AI 对话', Icons.chat_bubble_outline, Color(0xFF4F6EF7), RoutePaths.chat, Permissions.chat),
      const _Entry('知识库', Icons.folder_outlined, Color(0xFF22A06B), RoutePaths.kb, Permissions.kbList),
      const _Entry('知识库检索', Icons.search, Color(0xFFE8733A), RoutePaths.kb, Permissions.kbSearch),
      const _Entry('AI 助手配置', Icons.smart_toy_outlined, Color(0xFF7C5CFC), RoutePaths.chatConfig, Permissions.chatConfigList),
      const _Entry('模型配置', Icons.memory_outlined, Color(0xFF0B8BC4), RoutePaths.modelConfig, Permissions.modelList),
      const _Entry('长期记忆', Icons.psychology_outlined, Color(0xFFE0A400), RoutePaths.memory, Permissions.memoryList),
      const _Entry('联网搜索', Icons.public, Color(0xFF3A8BFF), RoutePaths.webSearch, Permissions.webSearchList),
      const _Entry('统计看板', Icons.insert_chart_outlined, Color(0xFFD3445C), RoutePaths.stats, Permissions.statsList),
    ];

    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () async => ref.invalidate(homeStatsProvider),
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              // 问候卡
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    colors: [scheme.primary, scheme.primary.withValues(alpha: 0.75)],
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(16),
                ),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 26,
                      backgroundColor: Colors.white.withValues(alpha: 0.2),
                      child: Text(
                        user?.username.isNotEmpty == true ? user!.username[0].toUpperCase() : '?',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 20,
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
                            '你好，${user?.displayName ?? ''}',
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 18,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            '欢迎使用 AI 知识库',
                            style: TextStyle(
                              color: Colors.white.withValues(alpha: 0.85),
                              fontSize: 13,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 20),
              // 统计概览
              if (auth.hasPerm(Permissions.statsList)) _buildStats(context, ref, statsAsync),
              if (auth.hasPerm(Permissions.statsList)) const SizedBox(height: 20),
              // 功能入口
              Text('功能', style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: Colors.grey.shade800)),
              const SizedBox(height: 12),
              GridView.count(
                crossAxisCount: 4,
                shrinkWrap: true,
                physics: const NeverScrollableScrollPhysics(),
                mainAxisSpacing: 12,
                crossAxisSpacing: 12,
                childAspectRatio: 0.82,
                children: [
                  for (final e in entries)
                    if (auth.hasPerm(e.perm))
                      InkWell(
                        borderRadius: BorderRadius.circular(12),
                        onTap: () => context.go(e.path),
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Container(
                              width: 48,
                              height: 48,
                              decoration: BoxDecoration(
                                color: e.color.withValues(alpha: 0.1),
                                borderRadius: BorderRadius.circular(14),
                              ),
                              child: Icon(e.icon, color: e.color, size: 26),
                            ),
                            const SizedBox(height: 8),
                            Text(e.label, style: const TextStyle(fontSize: 12)),
                          ],
                        ),
                      ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStats(BuildContext context, WidgetRef ref, AsyncValue<StatsSummaryData?> async) {
    return async.when(
      loading: () => const SizedBox(height: 110, child: LoadingView()),
      error: (e, _) => SizedBox(
        height: 110,
        child: ErrorView(message: '$e', onRetry: () => ref.invalidate(homeStatsProvider)),
      ),
      data: (data) {
        if (data == null) return const SizedBox.shrink();
        final items = [
          ('知识库', '${data.snapshot.kbTotal}', Icons.folder_outlined),
          ('文档', '${data.snapshot.documentTotal}', Icons.description_outlined),
          ('AI 配置', '${data.snapshot.chatConfigTotal}', Icons.smart_toy_outlined),
          ('对话次数', '${data.event.chatTotal}', Icons.forum_outlined),
        ];
        return Row(
          children: [
            for (final (label, count, icon) in items)
              Expanded(
                child: Container(
                  margin: const EdgeInsets.only(right: 8),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.grey.shade200),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Icon(icon, size: 20, color: Theme.of(context).colorScheme.primary),
                      const SizedBox(height: 8),
                      Text(
                        count,
                        style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w700),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      Text(label, style: TextStyle(fontSize: 11, color: Colors.grey.shade600)),
                    ],
                  ),
                ),
              ),
          ],
        );
      },
    );
  }
}
