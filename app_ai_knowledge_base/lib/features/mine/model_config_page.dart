import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/constants/app_constants.dart';
import '../../core/network/api_exception.dart';
import '../../core/utils/format.dart';
import '../../data/models/ai/model_config.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/model_config_repository.dart';
import '../../router/route_paths.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 模型配置列表
class ModelConfigPage extends ConsumerStatefulWidget {
  const ModelConfigPage({super.key});

  @override
  ConsumerState<ModelConfigPage> createState() => _ModelConfigPageState();
}

class _ModelConfigPageState extends ConsumerState<ModelConfigPage> {
  final _refreshController = RefreshController();
  final List<ModelConfigData> _list = [];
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

  Future<void> _load() async {
    setState(() {
      _loading = _list.isEmpty;
      _error = null;
    });
    try {
      final result = await ModelConfigRepository.list(page: 1, pageSize: 100);
      if (mounted) setState(() => _list..clear()..addAll(result.list));
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      _refreshController.refreshCompleted();
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _delete(ModelConfigData model) async {
    final ok = await showConfirmDialog(
      context,
      title: '删除模型配置',
      message: '确定删除「${model.name}」吗？',
      confirmText: '删除',
      danger: true,
    );
    if (!ok) return;
    try {
      await ModelConfigRepository.remove(model.id);
      showSuccessSnack(context, '删除成功');
      _load();
    } on ApiException catch (e) {
      showErrorSnack(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('模型配置')),
      body: _buildBody(),
      floatingActionButton: auth.hasPerm(Permissions.modelAdd)
          ? FloatingActionButton.extended(
              onPressed: () async {
                final changed = await context.push(RoutePaths.modelConfigNew);
                if (changed == true) _load();
              },
              icon: const Icon(Icons.add),
              label: const Text('新增模型'),
            )
          : null,
    );
  }

  Widget _buildBody() {
    if (_loading) return const LoadingView(text: '加载中...');
    if (_error != null && _list.isEmpty) {
      return ErrorView(message: _error!, onRetry: _load);
    }
    return SmartRefresher(
      controller: _refreshController,
      onRefresh: _load,
      child: _list.isEmpty
          ? const EmptyView(text: '暂无模型配置')
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: _list.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final model = _list[index];
                return Card(
                  child: ListTile(
                    leading: Icon(Icons.memory_outlined, color: model.status == '0' ? const Color(0xFF0B8BC4) : Colors.grey),
                    title: Row(
                      children: [
                        Flexible(child: Text(model.name, maxLines: 1, overflow: TextOverflow.ellipsis)),
                        if (model.isDefault) ...[
                          const SizedBox(width: 6),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
                            decoration: BoxDecoration(
                              color: Colors.green.withValues(alpha: 0.12),
                              borderRadius: BorderRadius.circular(4),
                            ),
                            child: const Text('默认', style: TextStyle(fontSize: 10, color: Colors.green)),
                          ),
                        ],
                      ],
                    ),
                    subtitle: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${model.provider} · ${model.modelName}',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '${model.scope == 'shared' ? '共享级' : '用户级'} · 所属：${(model.username?.isNotEmpty ?? false) ? model.username : '-'}${model.supportImage ? ' · 支持图片' : ''} · 更新于 ${formatDate(model.updatedAt, pattern: 'MM-dd')}',
                          style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                        ),
                      ],
                    ),
                    trailing: PopupMenuButton<String>(
                        onSelected: (value) {
                          switch (value) {
                            case 'edit':
                              context.push('/mine/model-config/edit/${model.id}');
                            case 'delete':
                              _delete(model);
                          }
                        },
                        itemBuilder: (context) => [
                          const PopupMenuItem(value: 'edit', child: Text('编辑')),
                          if (ref.read(authControllerProvider).hasPerm(Permissions.modelRemove))
                            const PopupMenuItem(value: 'delete', child: Text('删除', style: TextStyle(color: Colors.red))),
                        ],
                      ),
                      onTap: () => context.push('/mine/model-config/edit/${model.id}'),
                  ),
                );
              },
            ),
    );
  }
}
