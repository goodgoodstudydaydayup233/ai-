import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/constants/app_constants.dart';
import '../../core/network/api_exception.dart';
import '../../core/utils/format.dart';
import '../../data/models/ai/memory.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/memory_repository.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 长期记忆管理
class MemoryPage extends ConsumerStatefulWidget {
  const MemoryPage({super.key});

  @override
  ConsumerState<MemoryPage> createState() => _MemoryPageState();
}

class _MemoryPageState extends ConsumerState<MemoryPage> {
  final _refreshController = RefreshController();
  final List<MemoryData> _list = [];
  String? _keyword;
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
    if (refresh) _page = 1;
    setState(() {
      _loading = _list.isEmpty;
      _error = null;
    });
    try {
      final result = await MemoryRepository.list(page: _page, pageSize: 20, keyword: _keyword);
      setState(() {
        if (_page == 1) {
          _list..clear()..addAll(result.list);
        } else {
          _list.addAll(result.list);
        }
        _page++;
      });
      if (_page - 1 >= (result.total / 20).ceil()) {
        _refreshController.loadNoData();
      } else {
        _refreshController.loadComplete();
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      _refreshController.refreshCompleted();
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _addOrEdit([MemoryData? memory]) async {
    final result = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _MemoryEditor(memory: memory),
    );
    if (result == true) _load(refresh: true);
  }

  Future<void> _delete(MemoryData memory) async {
    final ok = await showConfirmDialog(
      context,
      title: '删除记忆',
      message: '确定删除这条记忆吗？',
      confirmText: '删除',
      danger: true,
    );
    if (!ok) return;
    try {
      await MemoryRepository.remove(memory.id);
      showSuccessSnack(context, '删除成功');
      _load(refresh: true);
    } on ApiException catch (e) {
      showErrorSnack(context, e.message);
    }
  }

  Future<void> _cleanup() async {
    final ok = await showConfirmDialog(context, title: '清理过期记忆', message: '将清理所有超出保留天数的记忆，确定继续吗？');
    if (!ok) return;
    try {
      final cleaned = await MemoryRepository.cleanup();
      showSuccessSnack(context, '已清理 $cleaned 条过期记忆');
      _load(refresh: true);
    } on ApiException catch (e) {
      showErrorSnack(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('长期记忆'),
        actions: [
          if (auth.hasPerm(Permissions.memoryCleanup))
            IconButton(tooltip: '清理过期', icon: const Icon(Icons.cleaning_services_outlined), onPressed: _cleanup),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
            child: TextField(
              decoration: const InputDecoration(hintText: '搜索记忆内容', prefixIcon: Icon(Icons.search), isDense: true),
              onSubmitted: (v) {
                _keyword = v.trim().isEmpty ? null : v.trim();
                _load(refresh: true);
              },
            ),
          ),
          Expanded(child: _buildBody()),
        ],
      ),
      floatingActionButton: auth.hasPerm(Permissions.memoryAdd)
          ? FloatingActionButton.extended(onPressed: _addOrEdit, icon: const Icon(Icons.add), label: const Text('新增记忆'))
          : null,
    );
  }

  Widget _buildBody() {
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
          ? const EmptyView(text: '暂无记忆')
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: _list.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final memory = _list[index];
                return Card(
                  child: ListTile(
                    leading: CircleAvatar(
                      radius: 18,
                      backgroundColor: _categoryColor(memory.category).withValues(alpha: 0.12),
                      child: Text(
                        MemoryCategory.label(memory.category).characters.first,
                        style: TextStyle(fontSize: 13, color: _categoryColor(memory.category)),
                      ),
                    ),
                    title: Text(memory.content, maxLines: 2, overflow: TextOverflow.ellipsis),
                    subtitle: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${MemoryCategory.label(memory.category)} · 重要度 ${memory.importance} · ${memory.source == 'auto' ? '自动抽取' : '手动'}',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                        ),
                        if (memory.chatConfigName != null)
                          Text(
                            '归属：${memory.chatConfigName}',
                            style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                          ),
                        Text(formatDate(memory.createdAt), style: TextStyle(fontSize: 11, color: Colors.grey.shade500)),
                      ],
                    ),
                    trailing: PopupMenuButton<String>(
                      onSelected: (value) {
                        switch (value) {
                          case 'edit':
                            _addOrEdit(memory);
                          case 'delete':
                            _delete(memory);
                        }
                      },
                      itemBuilder: (context) => [
                        if (ref.read(authControllerProvider).hasPerm(Permissions.memoryEdit))
                          const PopupMenuItem(value: 'edit', child: Text('编辑')),
                        if (ref.read(authControllerProvider).hasPerm(Permissions.memoryRemove))
                          const PopupMenuItem(value: 'delete', child: Text('删除', style: TextStyle(color: Colors.red))),
                      ],
                    ),
                  ),
                );
              },
            ),
    );
  }

  Color _categoryColor(String? category) {
    switch (category) {
      case MemoryCategory.userProfile:
        return const Color(0xFF7C5CFC);
      case MemoryCategory.fact:
        return const Color(0xFF0B8BC4);
      case MemoryCategory.preference:
        return const Color(0xFFE0A400);
      default:
        return const Color(0xFF6B7280);
    }
  }
}

/// 记忆编辑弹层
class _MemoryEditor extends StatefulWidget {
  final MemoryData? memory;

  const _MemoryEditor({this.memory});

  @override
  State<_MemoryEditor> createState() => _MemoryEditorState();
}

class _MemoryEditorState extends State<_MemoryEditor> {
  final _contentController = TextEditingController();
  String _category = MemoryCategory.general;
  double _importance = 1;
  bool _saving = false;

  bool get _isEdit => widget.memory != null;

  @override
  void initState() {
    super.initState();
    final memory = widget.memory;
    if (memory != null) {
      _contentController.text = memory.content;
      _category = memory.category;
      _importance = memory.importance.toDouble();
    }
  }

  @override
  void dispose() {
    _contentController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final content = _contentController.text.trim();
    if (content.isEmpty) {
      showErrorSnack(context, '请输入记忆内容');
      return;
    }
    setState(() => _saving = true);
    try {
      if (_isEdit) {
        await MemoryRepository.update(
          widget.memory!.id,
          content: content,
          category: _category,
          importance: _importance.toInt(),
        );
      } else {
        await MemoryRepository.create(
          chatConfigId: 0,
          content: content,
          category: _category,
          importance: _importance.toInt(),
        );
      }
      if (mounted) {
        showSuccessSnack(context, _isEdit ? '保存成功' : '新增成功');
        Navigator.pop(context, true);
      }
    } on ApiException catch (e) {
      if (mounted) showErrorSnack(context, e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(_isEdit ? '编辑记忆' : '新增记忆', style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
            const SizedBox(height: 16),
            TextField(
              controller: _contentController,
              maxLines: 3,
              decoration: const InputDecoration(labelText: '记忆内容 *', alignLabelWithHint: true),
            ),
            const SizedBox(height: 16),
            Text('类型', style: TextStyle(fontSize: 13, color: Colors.grey.shade600)),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                for (final c in MemoryCategory.values)
                  ChoiceChip(
                    label: Text(MemoryCategory.label(c)),
                    selected: _category == c,
                    onSelected: (_) => setState(() => _category = c),
                  ),
              ],
            ),
            const SizedBox(height: 12),
            Text('重要度：${_importance.toInt()}', style: TextStyle(fontSize: 13, color: Colors.grey.shade600)),
            Slider(
              value: _importance,
              min: 1,
              max: 5,
              divisions: 4,
              label: '${_importance.toInt()}',
              onChanged: (v) => setState(() => _importance = v),
            ),
            const SizedBox(height: 8),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: _saving ? null : _save,
                child: _saving
                    ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                    : Text(_isEdit ? '保存' : '新增'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
