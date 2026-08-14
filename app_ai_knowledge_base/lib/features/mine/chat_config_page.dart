import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/constants/app_constants.dart';
import '../../core/network/api_exception.dart';
import '../../core/utils/format.dart';
import '../../data/models/ai/chat_config.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/chat_config_repository.dart';
import '../../router/route_paths.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// AI 助手配置列表
class ChatConfigPage extends ConsumerStatefulWidget {
  const ChatConfigPage({super.key});

  @override
  ConsumerState<ChatConfigPage> createState() => _ChatConfigPageState();
}

class _ChatConfigPageState extends ConsumerState<ChatConfigPage> {
  final _refreshController = RefreshController();
  final List<ChatConfigData> _list = [];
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
      final result = await ChatConfigRepository.list(page: 1, pageSize: 100);
      if (mounted) setState(() => _list..clear()..addAll(result.list));
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      _refreshController.refreshCompleted();
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _delete(ChatConfigData config) async {
    final ok = await showConfirmDialog(
      context,
      title: '删除 AI 配置',
      message: '确定删除「${config.name}」吗？',
      confirmText: '删除',
      danger: true,
    );
    if (!ok) return;
    try {
      await ChatConfigRepository.remove(config.id);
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
      appBar: AppBar(title: const Text('AI 助手配置')),
      body: _buildBody(),
      floatingActionButton: auth.hasPerm(Permissions.chatConfigAdd)
          ? FloatingActionButton.extended(
              onPressed: () async {
                final changed = await context.push(RoutePaths.chatConfigNew);
                if (changed == true) _load();
              },
              icon: const Icon(Icons.add),
              label: const Text('新增配置'),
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
          ? const EmptyView(text: '暂无 AI 配置')
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: _list.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final config = _list[index];
                return Card(
                  child: ListTile(
                    leading: Icon(
                      Icons.smart_toy_outlined,
                      color: config.status == '0' ? const Color(0xFF7C5CFC) : Colors.grey,
                    ),
                    title: Row(
                      children: [
                        Flexible(child: Text(config.name, maxLines: 1, overflow: TextOverflow.ellipsis)),
                        if (config.isDefault) ...[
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
                          [
                            if (config.username != null && config.username!.isNotEmpty)
                              '所属 ${config.username}',
                            if (config.memoryRounds > 0) '记忆 ${config.memoryRounds} 轮',
                            if (config.hasLongMemory) '长期记忆',
                            if (config.kbIds.isNotEmpty) '知识库 ${config.kbIds.length} 个',
                            if (config.webSearch) '联网搜索',
                          ].join(' · '),
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '更新于 ${formatDate(config.updatedAt, pattern: 'MM-dd HH:mm')}',
                          style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                        ),
                      ],
                    ),
                    trailing: PopupMenuButton<String>(
                      onSelected: (value) {
                        switch (value) {
                          case 'edit':
                            context.push('/mine/chat-config/edit/${config.id}');
                          case 'delete':
                            _delete(config);
                        }
                      },
                      itemBuilder: (context) => [
                        if (ref.read(authControllerProvider).hasPerm(Permissions.chatConfigEdit))
                          const PopupMenuItem(value: 'edit', child: Text('编辑')),
                        if (ref.read(authControllerProvider).hasPerm(Permissions.chatConfigRemove))
                          const PopupMenuItem(value: 'delete', child: Text('删除', style: TextStyle(color: Colors.red))),
                      ],
                    ),
                    onTap: () => context.push('/mine/chat-config/edit/${config.id}'),
                  ),
                );
              },
            ),
    );
  }
}
