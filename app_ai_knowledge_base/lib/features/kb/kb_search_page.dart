import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:open_filex/open_filex.dart';
import 'package:path_provider/path_provider.dart';

import '../../core/network/api_exception.dart';
import '../../data/models/ai/search_result.dart';
import '../../data/repositories/ai/kb_repository.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 知识库内向量检索
class KbSearchPage extends ConsumerStatefulWidget {
  final int kbId;
  final String kbName;

  const KbSearchPage({super.key, required this.kbId, this.kbName = ''});

  @override
  ConsumerState<KbSearchPage> createState() => _KbSearchPageState();
}

class _KbSearchPageState extends ConsumerState<KbSearchPage> {
  final _queryController = TextEditingController();
  List<SearchHit>? _results;
  bool _loading = false;
  String? _error;

  @override
  void dispose() {
    _queryController.dispose();
    super.dispose();
  }

  Future<void> _search() async {
    final query = _queryController.text.trim();
    if (query.isEmpty) return;
    setState(() {
      _loading = true;
      _error = null;
      _results = null;
    });
    try {
      final result = await KbRepository.search(widget.kbId, query: query, topK: 10);
      if (mounted) setState(() => _results = result.list);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openDocument(SearchHit hit) async {
    try {
      final bytes = await KbRepository.downloadDocument(hit.docId);
      final dir = await getTemporaryDirectory();
      final file = File('${dir.path}/${hit.fileName}');
      await file.writeAsBytes(bytes);
      await OpenFilex.open(file.path);
    } on ApiException catch (e) {
      if (mounted) showErrorSnack(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final title = widget.kbName.isNotEmpty ? '「${widget.kbName}」检索' : '知识库检索';
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _queryController,
                    decoration: const InputDecoration(
                      hintText: '输入问题，语义检索知识库内容',
                      prefixIcon: Icon(Icons.search),
                    ),
                    onSubmitted: (_) => _search(),
                  ),
                ),
                const SizedBox(width: 10),
                FilledButton(onPressed: _loading ? null : _search, child: const Text('检索')),
              ],
            ),
          ),
          Expanded(child: _buildResults()),
        ],
      ),
    );
  }

  Widget _buildResults() {
    if (_loading) return const LoadingView(text: '检索中...');
    if (_error != null) return ErrorView(message: _error!, onRetry: _search);
    final results = _results;
    if (results == null) return const EmptyView(text: '输入问题开始检索', icon: Icons.search);
    if (results.isEmpty) return const EmptyView(text: '未检索到相关内容');
    return ListView.separated(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
      itemCount: results.length,
      separatorBuilder: (_, __) => const SizedBox(height: 10),
      itemBuilder: (context, index) {
        final hit = results[index];
        return Card(
          child: InkWell(
            borderRadius: BorderRadius.circular(12),
            onTap: () => _openDocument(hit),
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.description_outlined, size: 16, color: Color(0xFF4F6EF7)),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          hit.fileName,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 14),
                        ),
                      ),
                      Text(
                        '第 ${hit.chunkIndex} 段',
                        style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    hit.content,
                    maxLines: 4,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(fontSize: 13, color: Colors.grey.shade700, height: 1.5),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    '相似度 ${(hit.distance * 100).toStringAsFixed(1)}%',
                    style: TextStyle(fontSize: 11, color: Colors.grey.shade500),
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}
