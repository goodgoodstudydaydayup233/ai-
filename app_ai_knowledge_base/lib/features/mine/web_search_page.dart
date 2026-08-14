import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/network/api_exception.dart';
import '../../core/utils/format.dart';
import '../../data/models/ai/web_search_config.dart';
import '../../data/repositories/ai/web_search_config_repository.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/empty_view.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 联网搜索配置（多服务商独立配置 + 共享回退偏好）
class WebSearchPage extends ConsumerStatefulWidget {
  const WebSearchPage({super.key});

  @override
  ConsumerState<WebSearchPage> createState() => _WebSearchPageState();
}

class _WebSearchPageState extends ConsumerState<WebSearchPage> {
  final _refreshController = RefreshController();
  List<WebSearchConfigData> _configs = [];
  WebSearchPrefData _pref = const WebSearchPrefData();
  bool _loading = true;
  bool _savingPref = false;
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
      _loading = _configs.isEmpty;
      _error = null;
    });
    try {
      final results = await Future.wait([
        WebSearchConfigRepository.current(),
        WebSearchConfigRepository.pref(),
      ]);
      if (mounted) {
        setState(() {
          _configs = results[0] as List<WebSearchConfigData>;
          _pref = results[1] as WebSearchPrefData;
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      _refreshController.refreshCompleted();
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _togglePref(bool value) async {
    setState(() => _savingPref = true);
    try {
      final pref = await WebSearchConfigRepository.setPref(value);
      if (mounted) setState(() => _pref = pref);
    } on ApiException catch (e) {
      if (mounted) showErrorSnack(context, e.message);
    } finally {
      if (mounted) setState(() => _savingPref = false);
    }
  }

  Future<void> _edit(WebSearchProviderOption option, [WebSearchConfigData? config]) async {
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _WebSearchEditor(option: option, config: config),
    );
    if (saved == true) _load();
  }

  Future<void> _remove(WebSearchConfigData config) async {
    final ok = await showConfirmDialog(
      context,
      title: '清除配置',
      message: '确定清除「${config.provider}」的联网搜索配置吗？',
      confirmText: '清除',
      danger: true,
    );
    if (!ok) return;
    try {
      await WebSearchConfigRepository.removeCurrent(config.provider);
      showSuccessSnack(context, '已清除');
      _load();
    } on ApiException catch (e) {
      showErrorSnack(context, e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('联网搜索配置')),
      body: _buildBody(),
    );
  }

  Widget _buildBody() {
    if (_loading) return const LoadingView(text: '加载中...');
    if (_error != null && _configs.isEmpty) {
      return ErrorView(message: _error!, onRetry: _load);
    }
    final userConfigs = _configs.where((c) => c.scope == 'user').toList();
    final sharedConfigs = _configs.where((c) => c.scope == 'shared').toList();

    return SmartRefresher(
      controller: _refreshController,
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // 共享回退偏好
          Card(
            child: SwitchListTile(
              title: const Text('共享回退', style: TextStyle(fontSize: 15)),
              subtitle: const Text('用户级未配置时，回退使用平台共享级配置'),
              value: _pref.useShared,
              onChanged: _savingPref ? null : _togglePref,
            ),
          ),
          const SizedBox(height: 12),
          if (sharedConfigs.isNotEmpty) ...[
            _sectionTitle('平台共享配置（回退来源）'),
            for (final config in sharedConfigs) _sharedTile(config),
            const SizedBox(height: 12),
          ],
          _sectionTitle('我的配置'),
          for (final option in WebSearchProviderOption.all)
            _buildProviderCard(option, userConfigs),
          if (userConfigs.isEmpty && sharedConfigs.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 40),
              child: EmptyView(text: '暂未配置，请在下方为服务商填写 API Key'),
            ),
        ],
      ),
    );
  }

  Widget _sectionTitle(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8, top: 4),
      child: Text(text, style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: Colors.grey.shade800)),
    );
  }

  Widget _buildProviderCard(WebSearchProviderOption option, List<WebSearchConfigData> userConfigs) {
    final config = userConfigs.where((c) => c.provider == option.value).firstOrNull;
    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Row(
          children: [
            Icon(Icons.public, color: config?.status == '0' ? const Color(0xFF3A8BFF) : Colors.grey),
            const SizedBox(width: 12),
            Expanded(
              child: config == null
                  ? Text(
                      '${option.label}（未配置）',
                      style: TextStyle(fontSize: 14, color: Colors.grey.shade500),
                    )
                  : Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${option.label}${config.status == '0' ? '' : '（停用）'}',
                          style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 2),
                        Text(
                          'Key ${_maskKey(config.apiKey)} · 返回 ${config.count} 条 · ${FreshnessOption.labelOf(option.value, config.freshness)} · 更新于 ${formatDate(config.updatedAt, pattern: 'MM-dd')}',
                          style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                        ),
                      ],
                    ),
            ),
            TextButton(
              onPressed: config == null
                  ? () => _edit(option)
                  : () => _edit(option, config),
              child: Text(config == null ? '去配置' : '编辑'),
            ),
            if (config != null)
              IconButton(
                tooltip: '清除',
                icon: const Icon(Icons.delete_outline, size: 20),
                onPressed: () => _remove(config),
              ),
          ],
        ),
      ),
    );
  }

  Widget _sharedTile(WebSearchConfigData config) {
    return Card(
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        dense: true,
        leading: const Icon(Icons.vpn_lock_outlined, size: 22),
        title: Text(WebSearchProviderOption.all.firstWhere((o) => o.value == config.provider).label),
        subtitle: Text(
          'Key ${_maskKey(config.apiKey)} · 返回 ${config.count} 条 · ${FreshnessOption.labelOf(config.provider, config.freshness)}',
        ),
        trailing: const Text('共享级', style: TextStyle(fontSize: 11, color: Colors.orange)),
      ),
    );
  }

  String _maskKey(String key) {
    if (key.isEmpty) return '未设置';
    if (key.length <= 8) return '***';
    return '${key.substring(0, 4)}***${key.substring(key.length - 4)}';
  }
}

/// 服务商配置编辑弹层
class _WebSearchEditor extends StatefulWidget {
  final WebSearchProviderOption option;
  final WebSearchConfigData? config;

  const _WebSearchEditor({required this.option, this.config});

  @override
  State<_WebSearchEditor> createState() => _WebSearchEditorState();
}

class _WebSearchEditorState extends State<_WebSearchEditor> {
  final _apiKeyController = TextEditingController();
  final _baseUrlController = TextEditingController();
  final _remarkController = TextEditingController();

  int _count = 5;
  String _freshness = 'noLimit';
  String _status = '0';
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    final config = widget.config;
    if (config != null) {
      _baseUrlController.text = config.baseUrl ?? '';
      _remarkController.text = config.remark ?? '';
      _count = config.count;
      _freshness = config.freshness;
      _status = config.status;
    }
  }

  @override
  void dispose() {
    _apiKeyController.dispose();
    _baseUrlController.dispose();
    _remarkController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final key = _apiKeyController.text.trim();
    if (widget.config == null && key.isEmpty) {
      showErrorSnack(context, '首次配置需填写 API Key');
      return;
    }
    setState(() => _saving = true);
    try {
      await WebSearchConfigRepository.save({
        'provider': widget.option.value,
        if (key.isNotEmpty) 'api_key': key,
        if (_baseUrlController.text.trim().isNotEmpty)
          'base_url': _baseUrlController.text.trim()
        else
          'base_url': null,
        'count': _count,
        'freshness': _freshness,
        'status': _status,
        if (_remarkController.text.trim().isNotEmpty) 'remark': _remarkController.text.trim(),
      });
      if (mounted) {
        showSuccessSnack(context, '保存成功');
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
    final options = FreshnessOption.of(widget.option.value);
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(widget.option.label, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
            const SizedBox(height: 16),
            TextField(
              controller: _apiKeyController,
              obscureText: true,
              decoration: InputDecoration(
                labelText: widget.config == null ? 'API Key *' : 'API Key（留空保持不变）',
                helperText: '${widget.option.keyPrefix} 开头',
              ),
            ),
            const SizedBox(height: 16),
            TextField(
              controller: _baseUrlController,
              decoration: const InputDecoration(labelText: 'Base URL（留空用服务商默认）'),
            ),
            const SizedBox(height: 16),
            Text('返回条数', style: TextStyle(fontSize: 13, color: Colors.grey.shade600)),
            DropdownButtonFormField<int>(
              initialValue: _count,
              decoration: const InputDecoration(isDense: true),
              items: [
                for (final n in [3, 5, 8, 10])
                  DropdownMenuItem(value: n, child: Text('$n 条')),
              ],
              onChanged: (v) => setState(() => _count = v ?? 5),
            ),
            const SizedBox(height: 12),
            Text('时间过滤', style: TextStyle(fontSize: 13, color: Colors.grey.shade600)),
            DropdownButtonFormField<String>(
              initialValue: _freshness,
              decoration: const InputDecoration(isDense: true),
              items: [
                for (final o in options)
                  DropdownMenuItem(value: o.value, child: Text(o.label)),
              ],
              onChanged: (v) => setState(() => _freshness = v ?? 'noLimit'),
            ),
            const SizedBox(height: 12),
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('启用', style: TextStyle(fontSize: 14)),
              trailing: Switch(
                value: _status == '0',
                onChanged: (v) => setState(() => _status = v ? '0' : '1'),
              ),
            ),
            TextField(
              controller: _remarkController,
              decoration: const InputDecoration(labelText: '备注'),
              maxLines: 2,
            ),
            const SizedBox(height: 16),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: _saving ? null : _save,
                child: _saving
                    ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                    : const Text('保存'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
