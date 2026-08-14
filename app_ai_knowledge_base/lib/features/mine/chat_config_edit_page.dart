import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/network/api_exception.dart';
import '../../data/models/ai/chat_config.dart';
import '../../data/models/ai/kb.dart';
import '../../data/repositories/ai/chat_config_repository.dart';
import '../../data/repositories/ai/kb_repository.dart';
import '../../shared/widgets/app_dialogs.dart';
import '../../shared/widgets/loading_view.dart';

/// AI 助手配置新建 / 编辑
class ChatConfigEditPage extends ConsumerStatefulWidget {
  final int? configId;

  const ChatConfigEditPage({super.key, this.configId});

  @override
  ConsumerState<ChatConfigEditPage> createState() => _ChatConfigEditPageState();
}

class _ChatConfigEditPageState extends ConsumerState<ChatConfigEditPage> {
  final _nameController = TextEditingController();
  final _systemPromptController = TextEditingController();
  final _greetingController = TextEditingController();
  final _remarkController = TextEditingController();
  final _memoryRoundsController = TextEditingController(text: '0');
  final _memoryIntervalController = TextEditingController(text: '60');
  final _memoryRetentionController = TextEditingController(text: '30');
  final _kbTopKController = TextEditingController(text: '5');
  final _memoryTopKController = TextEditingController(text: '3');
  final _maxTokensController = TextEditingController(text: '2048');

  List<Kb> _kbs = [];
  final Set<int> _selectedKbIds = {};

  bool _hasLongMemory = false;
  bool _memoryIsolated = false;
  bool _kbExpansion = false;
  bool _kbCitations = false;
  bool _memoryExpansion = false;
  bool _webSearch = false;
  bool _showThinking = false;
  bool _webCitations = false;
  bool _webErrorFeedback = false;
  bool _isDefault = false;
  String _status = '0';

  double _temperature = 0.7;
  bool _loading = true;
  bool _saving = false;
  String? _error;

  bool get _isEdit => widget.configId != null;

  @override
  void initState() {
    super.initState();
    _init();
  }

  @override
  void dispose() {
    _nameController.dispose();
    _systemPromptController.dispose();
    _greetingController.dispose();
    _remarkController.dispose();
    _memoryRoundsController.dispose();
    _memoryIntervalController.dispose();
    _memoryRetentionController.dispose();
    _kbTopKController.dispose();
    _memoryTopKController.dispose();
    _maxTokensController.dispose();
    super.dispose();
  }

  Future<void> _init() async {
    await _loadKbs();
    if (_isEdit) await _loadDetail();
    if (mounted) setState(() => _loading = false);
  }

  Future<void> _loadKbs() async {
    try {
      final result = await KbRepository.list(page: 1, pageSize: 100);
      if (mounted) setState(() => _kbs = result.list);
    } on ApiException {
      // 知识库列表加载失败不阻塞编辑
    }
  }

  Future<void> _loadDetail() async {
    try {
      final config = await ChatConfigRepository.detail(widget.configId!);
      if (!mounted) return;
      setState(() {
        _nameController.text = config.name;
        _systemPromptController.text = config.systemPrompt;
        _greetingController.text = config.greeting ?? '';
        _remarkController.text = config.remark ?? '';
        _memoryRoundsController.text = '${config.memoryRounds}';
        _memoryIntervalController.text = '${config.memoryExtractInterval}';
        _memoryRetentionController.text = '${config.memoryRetentionDays}';
        _kbTopKController.text = '${config.kbTopK}';
        _memoryTopKController.text = '${config.memoryTopK}';
        _maxTokensController.text = '${config.maxTokens}';
        _selectedKbIds..clear()..addAll(config.kbIds);
        _hasLongMemory = config.hasLongMemory;
        _memoryIsolated = config.memoryIsolated;
        _kbExpansion = config.kbExpansion;
        _kbCitations = config.kbCitations;
        _memoryExpansion = config.memoryExpansion;
        _webSearch = config.webSearch;
        _showThinking = config.showThinking;
        _webCitations = config.webCitations;
        _webErrorFeedback = config.webErrorFeedback;
        _isDefault = config.isDefault;
        _status = config.status;
        _temperature = config.temperature;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  int _numOf(TextEditingController controller, int fallback) {
    final v = int.tryParse(controller.text.trim());
    return v == null || v < 0 ? fallback : v;
  }

  Future<void> _save() async {
    final name = _nameController.text.trim();
    if (name.isEmpty) {
      showErrorSnack(context, '请填写配置名称');
      return;
    }
    final config = ChatConfigData(
      id: widget.configId ?? 0,
      name: name,
      systemPrompt: _systemPromptController.text.trim(),
      greeting: _greetingController.text.trim().isEmpty ? null : _greetingController.text.trim(),
      remark: _remarkController.text.trim().isEmpty ? null : _remarkController.text.trim(),
      memoryRounds: _numOf(_memoryRoundsController, 0),
      kbIds: _selectedKbIds.toList(),
      hasLongMemory: _hasLongMemory,
      memoryExtractInterval: _numOf(_memoryIntervalController, 60),
      memoryIsolated: _memoryIsolated,
      memoryRetentionDays: _numOf(_memoryRetentionController, 30),
      kbTopK: _numOf(_kbTopKController, 5),
      kbExpansion: _kbExpansion,
      kbCitations: _kbCitations,
      memoryTopK: _numOf(_memoryTopKController, 3),
      memoryExpansion: _memoryExpansion,
      webSearch: _webSearch,
      showThinking: _showThinking,
      webCitations: _webCitations,
      webErrorFeedback: _webErrorFeedback,
      temperature: _temperature,
      maxTokens: _numOf(_maxTokensController, 2048),
      isDefault: _isDefault,
      status: _status,
    );
    setState(() => _saving = true);
    try {
      if (_isEdit) {
        await ChatConfigRepository.update(widget.configId!, config);
      } else {
        await ChatConfigRepository.create(config);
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
    if (_loading) {
      return Scaffold(
        appBar: AppBar(title: Text(_isEdit ? '编辑 AI 配置' : '新增 AI 配置')),
        body: const LoadingView(),
      );
    }
    return Scaffold(
      appBar: AppBar(title: Text(_isEdit ? '编辑 AI 配置' : '新增 AI 配置')),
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
            decoration: const InputDecoration(labelText: '配置名称 *'),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _systemPromptController,
            maxLines: 4,
            decoration: const InputDecoration(labelText: '系统提示词（人设）', alignLabelWithHint: true),
          ),
          const SizedBox(height: 16),
          TextField(
            controller: _greetingController,
            decoration: const InputDecoration(labelText: '开场问候语'),
          ),
          const SizedBox(height: 20),

          _sectionTitle('知识库'),
          _kbSelector(),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('检索引用（回答附带来源）', style: TextStyle(fontSize: 14)),
            value: _kbCitations,
            onChanged: (v) => setState(() => _kbCitations = v),
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('检索扩展（多轮同义检索）', style: TextStyle(fontSize: 14)),
            value: _kbExpansion,
            onChanged: (v) => setState(() => _kbExpansion = v),
          ),
          TextField(
            controller: _kbTopKController,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: '知识库召回条数 TopK', isDense: true),
          ),
          const SizedBox(height: 20),

          _sectionTitle('长期记忆'),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('启用长期记忆', style: TextStyle(fontSize: 14)),
            value: _hasLongMemory,
            onChanged: (v) => setState(() => _hasLongMemory = v),
          ),
          if (_hasLongMemory) ...[
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('记忆隔离（不同对话互不共享）', style: TextStyle(fontSize: 14)),
              value: _memoryIsolated,
              onChanged: (v) => setState(() => _memoryIsolated = v),
            ),
            TextField(
              controller: _memoryIntervalController,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: '抽取间隔（分钟）', isDense: true),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _memoryRetentionController,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: '记忆保留天数', isDense: true),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _memoryTopKController,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: '记忆召回条数 TopK', isDense: true),
            ),
          ],
          const SizedBox(height: 20),

          _sectionTitle('对话记忆 & 参数'),
          TextField(
            controller: _memoryRoundsController,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: '短对话记忆轮数（0=关闭）', isDense: true),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _maxTokensController,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(labelText: '最大输出 Token', isDense: true),
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              Text('温度', style: TextStyle(fontSize: 14, color: Colors.grey.shade700)),
              const SizedBox(width: 12),
              Expanded(
                child: Slider(
                  value: _temperature,
                  min: 0,
                  max: 2,
                  divisions: 20,
                  label: _temperature.toStringAsFixed(1),
                  onChanged: (v) => setState(() => _temperature = v),
                ),
              ),
              SizedBox(width: 36, child: Text(_temperature.toStringAsFixed(1), textAlign: TextAlign.end)),
            ],
          ),
          const SizedBox(height: 12),

          _sectionTitle('联网搜索 & 展示'),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('启用联网搜索', style: TextStyle(fontSize: 14)),
            value: _webSearch,
            onChanged: (v) => setState(() => _webSearch = v),
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('展示思考过程', style: TextStyle(fontSize: 14)),
            value: _showThinking,
            onChanged: (v) => setState(() => _showThinking = v),
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('联网来源引用', style: TextStyle(fontSize: 14)),
            value: _webCitations,
            onChanged: (v) => setState(() => _webCitations = v),
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('联网失败时提示反馈', style: TextStyle(fontSize: 14)),
            value: _webErrorFeedback,
            onChanged: (v) => setState(() => _webErrorFeedback = v),
          ),
          const SizedBox(height: 12),

          _sectionTitle('其他'),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('设为默认配置', style: TextStyle(fontSize: 14)),
            value: _isDefault,
            onChanged: (v) => setState(() => _isDefault = v),
          ),
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('状态', style: TextStyle(fontSize: 14)),
            trailing: SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: '0', label: Text('启用')),
                ButtonSegment(value: '1', label: Text('停用')),
              ],
              selected: {_status},
              onSelectionChanged: (s) => setState(() => _status = s.first),
            ),
          ),
          TextField(
            controller: _remarkController,
            decoration: const InputDecoration(labelText: '备注', alignLabelWithHint: true),
            maxLines: 2,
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

  Widget _sectionTitle(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Text(text, style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: Colors.grey.shade800)),
    );
  }

  /// 知识库多选
  Widget _kbSelector() {
    final selectedNames = _kbs.where((kb) => _selectedKbIds.contains(kb.id)).map((kb) => kb.name).toList();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        InkWell(
          onTap: () => _openKbPicker(),
          child: InputDecorator(
            decoration: const InputDecoration(labelText: '关联知识库（可多选）', isDense: true),
            child: selectedNames.isEmpty
                ? Text('未选择', style: TextStyle(color: Colors.grey.shade500, fontSize: 13))
                : Text(
                    selectedNames.join('、'),
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 13),
                  ),
          ),
        ),
        if (_selectedKbIds.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text('已选 ${_selectedKbIds.length} 个', style: TextStyle(fontSize: 11, color: Colors.grey.shade500)),
          ),
      ],
    );
  }

  Future<void> _openKbPicker() async {
    final result = await showModalBottomSheet<Set<int>>(
      context: context,
      isScrollControlled: true,
      builder: (_) => _KbPicker(
        kbs: _kbs,
        selectedIds: Set.of(_selectedKbIds),
      ),
    );
    if (result != null && mounted) {
      setState(() {
        _selectedKbIds..clear()..addAll(result);
      });
    }
  }
}

/// 知识库多选底部弹层
class _KbPicker extends StatefulWidget {
  final List<Kb> kbs;
  final Set<int> selectedIds;

  const _KbPicker({required this.kbs, required this.selectedIds});

  @override
  State<_KbPicker> createState() => _KbPickerState();
}

class _KbPickerState extends State<_KbPicker> {
  late final Set<int> _selected;

  @override
  void initState() {
    super.initState();
    _selected = Set.of(widget.selectedIds);
  }

  @override
  Widget build(BuildContext context) {
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('选择知识库', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600)),
                IconButton(
                  onPressed: () => Navigator.pop(context, _selected),
                  icon: const Icon(Icons.check, color: Colors.green),
                ),
              ],
            ),
            const SizedBox(height: 4),
            Flexible(
              child: ListView(
                shrinkWrap: true,
                children: [
                  for (final kb in widget.kbs)
                    CheckboxListTile(
                      dense: true,
                      title: Text(kb.name, maxLines: 1, overflow: TextOverflow.ellipsis),
                      subtitle: Text('${kb.scope == 'shared' ? '共享级' : '用户级'} · ${kb.fileCount} 文档'),
                      value: _selected.contains(kb.id),
                      onChanged: (checked) {
                        setState(() {
                          if (checked == true) {
                            _selected.add(kb.id);
                          } else {
                            _selected.remove(kb.id);
                          }
                        });
                      },
                    ),
                  if (widget.kbs.isEmpty)
                    Padding(
                      padding: const EdgeInsets.all(24),
                      child: Center(child: Text('暂无知识库', style: TextStyle(color: Colors.grey.shade500))),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
