import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/network/api_exception.dart';
import '../../data/models/ai/kb.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/kb_repository.dart';
import '../../shared/widgets/app_dialogs.dart';

/// 知识库新建 / 编辑页
class KbEditPage extends ConsumerStatefulWidget {
  final int? kbId;

  const KbEditPage({super.key, this.kbId});

  @override
  ConsumerState<KbEditPage> createState() => _KbEditPageState();
}

class _KbEditPageState extends ConsumerState<KbEditPage> {
  final _nameController = TextEditingController();
  final _descController = TextEditingController();
  String? _vectorBackend;
  String _scope = 'user';
  VectorBackendsData? _backends;
  bool _saving = false;

  bool get _isEdit => widget.kbId != null;

  @override
  void initState() {
    super.initState();
    _loadBackends();
    if (_isEdit) _loadDetail();
  }

  @override
  void dispose() {
    _nameController.dispose();
    _descController.dispose();
    super.dispose();
  }

  Future<void> _loadBackends() async {
    try {
      final backends = await KbRepository.vectorBackends();
      if (mounted) {
        setState(() {
          _backends = backends;
          _vectorBackend = backends.chroma?.available == true ? 'chroma' : null;
          if (backends.milvus?.available == true && _vectorBackend == null) {
            _vectorBackend = 'milvus';
          }
        });
      }
    } on ApiException {
      // 探测失败保持默认
    }
  }

  Future<void> _loadDetail() async {
    try {
      final kb = await KbRepository.detail(widget.kbId!);
      if (mounted) {
        setState(() {
          _nameController.text = kb.name;
          _descController.text = kb.description ?? '';
          _vectorBackend = kb.vectorBackend;
          _scope = kb.scope;
        });
      }
    } on ApiException catch (e) {
      if (mounted) showErrorSnack(context, e.message);
    }
  }

  Future<void> _save() async {
    final name = _nameController.text.trim();
    if (name.isEmpty) {
      showErrorSnack(context, '请输入知识库名称');
      return;
    }
    setState(() => _saving = true);
    try {
      if (_isEdit) {
        await KbRepository.update(
          widget.kbId!,
          name: name,
          description: _descController.text.trim().isEmpty ? null : _descController.text.trim(),
        );
      } else {
        await KbRepository.create(
          name: name,
          description: _descController.text.trim().isEmpty ? null : _descController.text.trim(),
          vectorBackend: _vectorBackend,
          scope: _scope,
        );
      }
      if (mounted) {
        showSuccessSnack(context, _isEdit ? '保存成功' : '创建成功');
        context.pop(true);
      }
    } on ApiException catch (e) {
      if (mounted) showErrorSnack(context, e.message);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authControllerProvider);
    return Scaffold(
      appBar: AppBar(title: Text(_isEdit ? '编辑知识库' : '新建知识库')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(
            controller: _nameController,
            decoration: const InputDecoration(labelText: '名称 *'),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _descController,
            decoration: const InputDecoration(labelText: '描述', alignLabelWithHint: true),
            maxLines: 3,
          ),
          if (!_isEdit) ...[
            const SizedBox(height: 16),
            Text('向量库后端', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Colors.grey.shade700)),
            const SizedBox(height: 8),
            _buildBackendOptions(),
            const SizedBox(height: 16),
            Text('作用域', style: TextStyle(fontSize: 14, fontWeight: FontWeight.w600, color: Colors.grey.shade700)),
            const SizedBox(height: 8),
            SegmentedButton<String>(
              segments: [
                const ButtonSegment(value: 'user', label: Text('个人（仅自己可见）')),
                if (auth.isSuperAdmin)
                  const ButtonSegment(value: 'shared', label: Text('共享（全员可见）')),
              ],
              selected: {_scope},
              onSelectionChanged: (s) => setState(() => _scope = s.first),
            ),
          ],
          const SizedBox(height: 32),
          FilledButton(
            onPressed: _saving ? null : _save,
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(46)),
            child: _saving
                ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                : Text(_isEdit ? '保存' : '创建'),
          ),
        ],
      ),
    );
  }

  Widget _buildBackendOptions() {
    final milvus = _backends?.milvus;
    final chroma = _backends?.chroma;
    return Row(
      children: [
        _backendCard(
          label: 'Milvus',
          status: milvus,
          value: 'milvus',
          onTap: () => setState(() => _vectorBackend = 'milvus'),
        ),
        const SizedBox(width: 12),
        _backendCard(
          label: 'Chroma',
          status: chroma,
          value: 'chroma',
          onTap: () => setState(() => _vectorBackend = 'chroma'),
        ),
      ],
    );
  }

  Widget _backendCard({
    required String label,
    required VectorBackendStatus? status,
    required String value,
    required VoidCallback onTap,
  }) {
    final available = status?.available ?? true;
    final reason = status?.reason;
    final selected = _vectorBackend == value;
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(10),
        onTap: available ? onTap : null,
        child: Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(10),
            border: Border.all(
              color: selected ? Theme.of(context).colorScheme.primary : Colors.grey.shade300,
              width: selected ? 1.5 : 1,
            ),
            color: available ? null : Colors.grey.shade100,
          ),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(
                    selected ? Icons.radio_button_checked : Icons.radio_button_off,
                    size: 18,
                    color: selected ? Theme.of(context).colorScheme.primary : Colors.grey,
                  ),
                  const SizedBox(width: 6),
                  Text(label, style: const TextStyle(fontWeight: FontWeight.w600)),
                ],
              ),
              const SizedBox(height: 6),
              Text(
                reason ?? (available ? '可用' : '不可用'),
                style: TextStyle(fontSize: 11, color: available ? Colors.grey.shade600 : Colors.red.shade400),
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
              ),
            ],
          ),
        ),
      ),
    );
  }
}
