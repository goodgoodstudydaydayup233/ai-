import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/constants/app_constants.dart';
import '../../core/network/api_exception.dart';
import '../../data/models/ai/kb.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/kb_repository.dart';
import '../../router/route_paths.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 知识库列表
class KbListPage extends ConsumerStatefulWidget {
  const KbListPage({super.key});

  @override
  ConsumerState<KbListPage> createState() => _KbListPageState();
}

class _KbListPageState extends ConsumerState<KbListPage> {
  final _refreshController = RefreshController();
  final List<Kb> _list = [];
  int _page = 1;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _refreshController.dispose();
    super.dispose();
  }

  Future<void> _load({bool refresh = false}) async {
    if (refresh) {
      _page = 1;
    }
    setState(() {
      _loading = _list.isEmpty;
      _error = null;
    });
    try {
      final result = await KbRepository.list(page: _page, pageSize: 10);
      setState(() {
        if (_page == 1) {
          _list..clear()..addAll(result.list);
        } else {
          _list.addAll(result.list);
        }
        _page++;
      });
      if (_page - 1 >= (result.total / 10).ceil()) {
        _refreshController.loadNoData();
      } else {
        _refreshController.loadComplete();
      }
    } on ApiException catch (e) {
      if (mounted) {
        setState(() => _error = e.message);
        showErrorSnack(context, e.message);
      }
    } finally {
      _refreshController.refreshCompleted();
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _delete(Kb kb) async {
    final ok = await showConfirmDialog(
      context,
      title: '删除知识库',
      message: '将删除「${kb.name}」及其全部文档，且无法恢复，确定继续吗？',
      confirmText: '删除',
      danger: true,
    );
    if (!ok) return;
    try {
      await KbRepository.delete(kb.id);
      showSuccessSnack(context, '删除成功');
      _load(refresh: true);
    } on ApiException catch (e) {
      showErrorSnack(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('知识库')),
      body: _buildBody(auth),
      floatingActionButton: auth.hasPerm(Permissions.kbAdd)
          ? FloatingActionButton.extended(
              onPressed: () async {
                final created = await context.push<bool>(RoutePaths.kbEdit);
                if (created == true) _load(refresh: true);
              },
              icon: const Icon(Icons.add),
              label: const Text('新建知识库'),
            )
          : null,
    );
  }

  Widget _buildBody(AuthState auth) {
    if (_loading) return const LoadingView(text: '加载中...');
    if (_error != null && _list.isEmpty) {
      return ErrorView(message: _error!, onRetry: () => _load(refresh: true));
    }
    return SmartRefresher(
      controller: _refreshController,
      enablePullUp: true,
      onRefresh: () => _load(refresh: true),
      onLoading: () => _load(),
      child: _list.isEmpty
          ? const EmptyView(text: '暂无知识库')
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: _list.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final kb = _list[index];
                return Card(
                  child: ListTile(
                    leading: Container(
                      width: 42,
                      height: 42,
                      decoration: BoxDecoration(
                        color: Theme.of(context).colorScheme.primary.withValues(alpha: 0.1),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: const Icon(Icons.folder_outlined, color: Color(0xFF4F6EF7)),
                    ),
                    title: Text(kb.name, maxLines: 1, overflow: TextOverflow.ellipsis),
                    subtitle: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        if (kb.description != null && kb.description!.isNotEmpty)
                          Text(kb.description!, maxLines: 1, overflow: TextOverflow.ellipsis),
                        const SizedBox(height: 4),
                        Row(
                          children: [
                            Text('${kb.fileCount} 个文档', style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                            const SizedBox(width: 8),
                            _ScopeTag(scope: kb.scope),
                            const SizedBox(width: 8),
                            Text(kb.vectorBackend, style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                          ],
                        ),
                      ],
                    ),
                    trailing: PopupMenuButton<String>(
                      onSelected: (value) {
                        switch (value) {
                          case 'edit':
                            context.push(RoutePaths.kbEditId.replaceAll(':id', '${kb.id}'));
                          case 'delete':
                            _delete(kb);
                        }
                      },
                      itemBuilder: (context) => [
                        if (auth.hasPerm(Permissions.kbEdit))
                          const PopupMenuItem(value: 'edit', child: Text('编辑')),
                        if (auth.hasPerm(Permissions.kbRemove))
                          const PopupMenuItem(value: 'delete', child: Text('删除', style: TextStyle(color: Colors.red))),
                      ],
                    ),
                    onTap: () => context.push(RoutePaths.kbDetail.replaceAll(':id', '${kb.id}')),
                  ),
                );
              },
            ),
    );
  }
}

/// 作用域标签
class _ScopeTag extends StatelessWidget {
  final String scope;

  const _ScopeTag({required this.scope});

  @override
  Widget build(BuildContext context) {
    final shared = scope == 'shared';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
      decoration: BoxDecoration(
        color: (shared ? Colors.orange : Colors.blue).withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Text(
        shared ? '共享' : '个人',
        style: TextStyle(fontSize: 10, color: shared ? Colors.orange.shade800 : Colors.blue.shade700),
      ),
    );
  }
}
