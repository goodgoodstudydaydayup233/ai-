import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/network/api_exception.dart';
import '../../core/utils/format.dart';
import '../../data/models/ai/oper_log.dart';
import '../../data/repositories/ai/oper_log_repository.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 操作日志（本人操作审计，只读）
class OperLogPage extends ConsumerStatefulWidget {
  const OperLogPage({super.key});

  @override
  ConsumerState<OperLogPage> createState() => _OperLogPageState();
}

class _OperLogPageState extends ConsumerState<OperLogPage> {
  final _refreshController = RefreshController();
  final _keywordController = TextEditingController();
  final List<OperLogData> _list = [];
  String? _keyword;
  String? _status;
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
    _keywordController.dispose();
    super.dispose();
  }

  Future<void> _load({bool refresh = false}) async {
    if (refresh) _page = 1;
    setState(() {
      _loading = _list.isEmpty;
      _error = null;
    });
    try {
      final result = await OperLogRepository.list(
        page: _page,
        pageSize: 20,
        keyword: _keyword,
        status: _status,
      );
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('操作日志')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _keywordController,
                    decoration: const InputDecoration(
                      hintText: '搜索操作内容',
                      prefixIcon: Icon(Icons.search),
                      isDense: true,
                    ),
                    onSubmitted: (v) {
                      _keyword = v.trim().isEmpty ? null : v.trim();
                      _load(refresh: true);
                    },
                  ),
                ),
                const SizedBox(width: 8),
                DropdownButtonHideUnderline(
                  child: DropdownButton<String?>(
                    value: _status,
                    hint: const Text('状态'),
                    items: const [
                      DropdownMenuItem(value: null, child: Text('全部')),
                      DropdownMenuItem(value: '0', child: Text('成功')),
                      DropdownMenuItem(value: '1', child: Text('失败')),
                    ],
                    onChanged: (v) {
                      _status = v;
                      _load(refresh: true);
                    },
                  ),
                ),
              ],
            ),
          ),
          Expanded(child: _buildBody()),
        ],
      ),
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
          ? const EmptyView(text: '暂无操作日志')
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: _list.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final log = _list[index];
                final failed = log.status == '1';
                return Card(
                  child: ListTile(
                    leading: CircleAvatar(
                      radius: 18,
                      backgroundColor: (failed ? Colors.red : Colors.green).withValues(alpha: 0.12),
                      child: Icon(
                        failed ? Icons.close : Icons.check,
                        size: 16,
                        color: failed ? Colors.red : Colors.green,
                      ),
                    ),
                    title: Text(
                      '${log.module} · ${log.action}',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    subtitle: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${log.method} ${log.path}',
                          style: TextStyle(fontSize: 11, color: Colors.grey.shade600),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                        const SizedBox(height: 2),
                        Text(
                          '${formatDate(log.createdAt)} · 耗时 ${log.durationMs}ms${log.ip != null ? ' · ${log.ip}' : ''}',
                          style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                        ),
                      ],
                    ),
                    onTap: () => _showDetail(log),
                  ),
                );
              },
            ),
    );
  }

  void _showDetail(OperLogData log) {
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (context) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(log.status == '1' ? Icons.close : Icons.check,
                      color: log.status == '1' ? Colors.red : Colors.green, size: 20),
                  const SizedBox(width: 8),
                  Text('${log.module} · ${log.action}',
                      style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
                ],
              ),
              const SizedBox(height: 16),
              _detailRow('请求方式', '${log.method} ${log.path}'),
              _detailRow('状态', log.status == '1' ? '失败' : '成功'),
              if (log.errorMessage != null) _detailRow('错误信息', log.errorMessage!),
              _detailRow('操作人', log.username ?? '-'),
              _detailRow('IP', log.ip ?? '-'),
              _detailRow('耗时', '${log.durationMs}ms'),
              _detailRow('时间', formatDate(log.createdAt)),
              if (log.params != null && log.params!.isNotEmpty) ...[
                const SizedBox(height: 8),
                Text('请求参数', style: TextStyle(fontSize: 12, color: Colors.grey.shade500)),
                const SizedBox(height: 4),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(10),
                  decoration: BoxDecoration(
                    color: Colors.grey.shade100,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: SelectableText(log.params!, style: const TextStyle(fontSize: 12)),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _detailRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(width: 70, child: Text(label, style: TextStyle(fontSize: 13, color: Colors.grey.shade500))),
          Expanded(child: Text(value, style: const TextStyle(fontSize: 13))),
        ],
      ),
    );
  }
}
