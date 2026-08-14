import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/network/api_exception.dart';
import '../../data/models/ai/model_config.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/model_config_repository.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/loading_view.dart';

/// 模型配置新建 / 编辑
class ModelConfigEditPage extends ConsumerStatefulWidget {
  final int? modelId;

  const ModelConfigEditPage({super.key, this.modelId});

  @override
  ConsumerState<ModelConfigEditPage> createState() => _ModelConfigEditPageState();
}

class _ModelConfigEditPageState extends ConsumerState<ModelConfigEditPage> {
  final _nameController = TextEditingController();
  final _modelNameController = TextEditingController();
  final _baseUrlController = TextEditingController();
  final _apiKeyController = TextEditingController();
  final _remarkController = TextEditingController();

  List<ProviderOption> _providers = [];
  ProviderOption? _provider;
  bool _isDefault = false;
  bool _supportImage = false;
  String _scope = 'user';
  bool _loading = true;
  bool _saving = false;
  String? _error;

  bool get _isEdit => widget.modelId != null;

  @override
  void initState() {
    super.initState();
    _init();
  }

  @override
  void dispose() {
    _nameController.dispose();
    _modelNameController.dispose();
    _baseUrlController.dispose();
    _apiKeyController.dispose();
    _remarkController.dispose();
    super.dispose();
  }

  Future<void> _init() async {
    try {
      final providers = await ModelConfigRepository.providers();
      if (mounted) {
        setState(() {
          _providers = providers;
          _provider = providers.isEmpty ? null : providers.first;
          if (_provider != null) {
            _baseUrlController.text = _provider!.defaultBaseUrl;
            if (_provider!.defaultModels.isNotEmpty) {
              _modelNameController.text = _provider!.defaultModels.first;
            }
          }
        });
      }
    } on ApiException {
      // 服务商列表失败不阻塞（可手动填写）
    }
    if (_isEdit) await _loadDetail();
    if (mounted) setState(() => _loading = false);
  }

  Future<void> _loadDetail() async {
    try {
      final model = await ModelConfigRepository.detail(widget.modelId!);
      if (!mounted) return;
      setState(() {
        _nameController.text = model.name;
        _modelNameController.text = model.modelName;
        _baseUrlController.text = model.baseUrl ?? '';
        _isDefault = model.isDefault;
        _supportImage = model.supportImage;
        _scope = model.scope;
        _remarkController.text = model.remark ?? '';
        if (_provider == null || _provider!.value != model.provider) {
          final match = _providers.where((p) => p.value == model.provider);
          if (match.isNotEmpty) {
            _provider = match.first;
          } else {
            _providers = [
              ..._providers,
              ProviderOption(value: model.provider, label: model.provider),
            ];
            _provider = _providers.last;
          }
        }
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  void _onProviderChanged(ProviderOption? option) {
    if (option == null) return;
    setState(() {
      _provider = option;
      _baseUrlController.text = option.defaultBaseUrl;
      if (option.defaultModels.isNotEmpty) {
        _modelNameController.text = option.defaultModels.first;
      }
    });
  }

  Future<void> _save() async {
    final name = _nameController.text.trim();
    final modelName = _modelNameController.text.trim();
    final provider = _provider?.value ?? '';
    if (name.isEmpty || modelName.isEmpty) {
      showErrorSnack(context, '请填写名称与模型名称');
      return;
    }
    final params = <String, dynamic>{
      'name': name,
      'provider': provider,
      'model_name': modelName,
      'base_url': _baseUrlController.text.trim().isEmpty ? null : _baseUrlController.text.trim(),
      'is_default': _isDefault,
      'support_image': _supportImage ? '1' : '0',
      'remark': _remarkController.text.trim().isEmpty ? null : _remarkController.text.trim(),
      if (_apiKeyController.text.trim().isNotEmpty) 'api_key': _apiKeyController.text.trim(),
      if (!_isEdit) 'scope': _scope,
    };
    setState(() => _saving = true);
    try {
      if (_isEdit) {
        await ModelConfigRepository.update(widget.modelId!, params);
      } else {
        await ModelConfigRepository.create(params);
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
    if (_loading) return Scaffold(appBar: AppBar(title: Text(_isEdit ? '编辑模型配置' : '新增模型配置')), body: const LoadingView());
    return Scaffold(
      appBar: AppBar(title: Text(_isEdit ? '编辑模型配置' : '新增模型配置')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (_error != null)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
            ),
          TextField(
            controller: _nameController,
            decoration: const InputDecoration(labelText: '名称 *'),
          ),
          const SizedBox(height: 16),
          DropdownButtonFormField<ProviderOption>(
            initialValue: _provider,
            decoration: const InputDecoration(labelText: '服务商 *'),
            items: [
              for (final p in _providers)
                DropdownMenuItem(value: p, child: Text(p.label)),
            ],
            onChanged: _onProviderChanged,
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _modelNameController,
            decoration: const InputDecoration(labelText: '模型名称 *'),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _baseUrlController,
            decoration: const InputDecoration(labelText: 'Base URL'),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _apiKeyController,
            obscureText: true,
            decoration: InputDecoration(
              labelText: _isEdit ? 'API Key（留空保持不变）' : 'API Key *',
            ),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _remarkController,
            decoration: const InputDecoration(labelText: '备注', alignLabelWithHint: true),
            maxLines: 2,
          ),
          const SizedBox(height: 8),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('设为默认模型', style: TextStyle(fontSize: 14)),
            value: _isDefault,
            onChanged: (v) => setState(() => _isDefault = v),
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('支持图片输入（多模态）', style: TextStyle(fontSize: 14)),
            value: _supportImage,
            onChanged: (v) => setState(() => _supportImage = v),
          ),
          if (!_isEdit && auth.isSuperAdmin)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('作用域', style: TextStyle(fontSize: 14)),
              trailing: SegmentedButton<String>(
                segments: const [
                  ButtonSegment(value: 'user', label: Text('个人')),
                  ButtonSegment(value: 'shared', label: Text('共享')),
                ],
                selected: {_scope},
                onSelectionChanged: (s) => setState(() => _scope = s.first),
              ),
            ),
          const SizedBox(height: 24),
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
}
