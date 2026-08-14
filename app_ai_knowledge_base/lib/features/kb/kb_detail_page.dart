import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/constants/app_constants.dart';
import '../../core/network/api_exception.dart';
import '../../core/network/token_holder.dart';
import '../../core/utils/format.dart';
import '../../data/models/ai/kb.dart';
import '../../data/models/ai/kb_document.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/kb_repository.dart';
import '../../router/route_paths.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 知识库详情：文档列表 + 上传 / 检索入口
class KbDetailPage extends ConsumerStatefulWidget {
  final int kbId;

  const KbDetailPage({super.key, required this.kbId});

  @override
  ConsumerState<KbDetailPage> createState() => _KbDetailPageState();
}

class _KbDetailPageState extends ConsumerState<KbDetailPage> {
  final _refreshController = RefreshController();
  Kb? _kb;
  final List<KbDocument> _documents = [];
  int _page = 1;
  int _total = 0;
  bool _loading = true;
  bool _uploading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadKb();
    _loadDocuments();
  }

  @override
  void dispose() {
    _refreshController.dispose();
    super.dispose();
  }

  Future<void> _loadKb() async {
    try {
      final kb = await KbRepository.detail(widget.kbId);
      if (mounted) setState(() => _kb = kb);
    } on ApiException {
      // 详情加载失败不影响文档列表
    }
  }

  Future<void> _loadDocuments({bool refresh = false}) async {
    if (refresh) _page = 1;
    setState(() {
      _loading = _documents.isEmpty;
      _error = null;
    });
    try {
      final result = await KbRepository.documents(widget.kbId, page: _page, pageSize: 20);
      setState(() {
        if (_page == 1) {
          _documents..clear()..addAll(result.list);
        } else {
          _documents.addAll(result.list);
        }
        _total = result.total;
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

  Future<void> _pickAndUpload() async {
    final picked = await FilePicker.platform.pickFiles();
    if (picked == null || picked.files.isEmpty || !mounted) return;
    final file = picked.files.single;
    setState(() => _uploading = true);
    try {
      final bytes = file.bytes ?? (file.path != null ? await File(file.path!).readAsBytes() : null);
      if (bytes == null) {
        showErrorSnack(context, '无法读取文件内容');
        return;
      }
      final doc = await KbRepository.uploadDocument(
        widget.kbId,
        UploadFileData(bytes: bytes, filename: file.name),
      );
      if (mounted) {
        showSuccessSnack(context, '「${doc.fileName}」上传成功，正在解析');
        _loadDocuments(refresh: true);
        _loadKb();
      }
    } on ApiException catch (e) {
      if (mounted) showErrorSnack(context, e.message);
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  Future<void> _rename(KbDocument doc) async {
    final controller = TextEditingController(text: doc.fileName);
    final name = await showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('重命名文档'),
        content: TextField(
          controller: controller,
          autofocus: true,
          decoration: const InputDecoration(labelText: '文件名'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('取消')),
          FilledButton(onPressed: () => Navigator.pop(context, controller.text.trim()), child: const Text('确定')),
        ],
      ),
    );
    controller.dispose();
    if (name == null || name.isEmpty || name == doc.fileName) return;
    try {
      await KbRepository.renameDocument(doc.id, name);
      showSuccessSnack(context, '重命名成功');
      _loadDocuments(refresh: true);
    } on ApiException catch (e) {
      showErrorSnack(context, e.message);
    }
  }

  Future<void> _deleteDocument(KbDocument doc) async {
    final ok = await showConfirmDialog(
      context,
      title: '删除文档',
      message: '确定删除「${doc.fileName}」吗？将同步清理向量分片。',
      confirmText: '删除',
      danger: true,
    );
    if (!ok) return;
    try {
      await KbRepository.deleteDocument(doc.id);
      showSuccessSnack(context, '删除成功');
      _loadDocuments(refresh: true);
      _loadKb();
    } on ApiException catch (e) {
      showErrorSnack(context, e.message);
    }
  }

  Future<void> _downloadAndOpen(KbDocument doc) async {
    try {
      showLoadingDialog();
      final bytes = await KbRepository.downloadDocument(doc.id);
      final dir = await getTemporaryDirectory();
      final file = File('${dir.path}/${doc.fileName}');
      await file.writeAsBytes(bytes);
      if (mounted) Navigator.pop(context);
      await OpenFilex.open(file.path);
    } on ApiException catch (e) {
      if (mounted) {
        Navigator.pop(context);
        showErrorSnack(context, e.message);
      }
    }
  }

  void showLoadingDialog() {
    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Center(child: SizedBox(width: 40, height: 40, child: CircularProgressIndicator())),
    );
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    final kb = _kb;
    return Scaffold(
      appBar: AppBar(
        title: Text(kb?.name ?? '知识库'),
        actions: [
          if (auth.hasPerm(Permissions.kbSearch))
            IconButton(
              tooltip: '检索',
              icon: const Icon(Icons.search),
              onPressed: () => context.push(
                '${RoutePaths.kbDetail.replaceAll(':id', '${widget.kbId}')}/search?name=${Uri.encodeComponent(kb?.name ?? '')}',
              ),
            ),
          if (auth.hasPerm(Permissions.kbEdit))
            IconButton(
              tooltip: '编辑',
              icon: const Icon(Icons.edit_outlined),
              onPressed: () async {
                final changed = await context.push(RoutePaths.kbEditId.replaceAll(':id', '${widget.kbId}'));
                if (changed == true) _loadKb();
              },
            ),
        ],
      ),
      body: Column(
        children: [
          if (kb != null) _buildKbHeader(kb),
          const Divider(height: 1),
          Expanded(child: _buildDocumentList(auth)),
        ],
      ),
      floatingActionButton: auth.hasPerm(Permissions.kbUpload)
          ? FloatingActionButton.extended(
              onPressed: _uploading ? null : _pickAndUpload,
              icon: _uploading
                  ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                  : const Icon(Icons.upload_file),
              label: Text(_uploading ? '上传中' : '上传文档'),
            )
          : null,
    );
  }

  Widget _buildKbHeader(Kb kb) {
    return Container(
      width: double.infinity,
      color: Colors.white,
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
      child: Row(
        children: [
          Icon(Icons.folder_outlined, color: Theme.of(context).colorScheme.primary),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              kb.description?.isNotEmpty == true ? kb.description! : '暂无描述',
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: TextStyle(color: Colors.grey.shade700, fontSize: 13),
            ),
          ),
          Text('${_total} 个文档', style: TextStyle(fontSize: 13, color: Colors.grey.shade600)),
        ],
      ),
    );
  }

  Widget _buildDocumentList(AuthState auth) {
    if (_loading) return const LoadingView(text: '加载中...');
    if (_error != null && _documents.isEmpty) {
      return ErrorView(message: _error!, onRetry: () => _loadDocuments(refresh: true));
    }
    return SmartRefresher(
      controller: _refreshController,
      enablePullUp: true,
      onRefresh: () => _loadDocuments(refresh: true),
      onLoading: () => _loadDocuments(),
      child: _documents.isEmpty
          ? const EmptyView(text: '暂无文档，点击下方按钮上传', icon: Icons.upload_file_outlined)
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: _documents.length,
              separatorBuilder: (_, __) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final doc = _documents[index];
                return Card(
                  child: ListTile(
                    leading: const Icon(Icons.description_outlined, color: Color(0xFF4F6EF7)),
                    title: Text(doc.fileName, maxLines: 1, overflow: TextOverflow.ellipsis),
                    subtitle: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${formatBytes(doc.fileSize)} · ${formatDate(doc.createdAt)}',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                        ),
                        const SizedBox(height: 4),
                        _ParseStatusChip(doc: doc),
                      ],
                    ),
                    trailing: PopupMenuButton<String>(
                      onSelected: (value) {
                        switch (value) {
                          case 'download':
                            _downloadAndOpen(doc);
                          case 'rename':
                            _rename(doc);
                          case 'delete':
                            _deleteDocument(doc);
                        }
                      },
                      itemBuilder: (context) => [
                        const PopupMenuItem(value: 'download', child: Text('下载 / 打开')),
                        if (auth.hasPerm(Permissions.kbEdit))
                          const PopupMenuItem(value: 'rename', child: Text('重命名')),
                        if (auth.hasPerm(Permissions.kbEdit))
                          const PopupMenuItem(value: 'delete', child: Text('删除', style: TextStyle(color: Colors.red))),
                      ],
                    ),
                    onTap: () => _downloadAndOpen(doc),
                  ),
                );
              },
            ),
    );
  }
}

class _ParseStatusChip extends StatelessWidget {
  final KbDocument doc;

  const _ParseStatusChip({required this.doc});

  @override
  Widget build(BuildContext context) {
    final failed = doc.parseStatus == ParseStatus.failed;
    final parsing = doc.parseStatus == ParseStatus.parsing;
    final success = doc.parseStatus == ParseStatus.success;
    final color = failed
        ? Colors.red
        : parsing
            ? Colors.orange
            : success
                ? Colors.green
                : Colors.grey;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.1),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (parsing) ...[
            SizedBox(width: 8, height: 8, child: CircularProgressIndicator(strokeWidth: 1.5, color: color)),
            const SizedBox(width: 4),
          ],
          Text(
            doc.parseDetail?.isNotEmpty == true ? '${ParseStatus.label(doc.parseStatus)}：${doc.parseDetail}' : ParseStatus.label(doc.parseStatus),
            style: TextStyle(fontSize: 11, color: color.shade700),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        ],
      ),
    );
  }
}
