import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/network/api_exception.dart';
import '../../data/models/ai/chat_session.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/ai/chat_session_repository.dart';
import '../../data/repositories/user_repository.dart';
import '../../router/route_paths.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// AI 对话页（会话记录列表）
///
/// 展示当前用户的会话记录（类似豆包/聊天工具的会话列表），支持：
/// - 新建会话、切换会话（进入对话页回看历史）
/// - 重命名（仅本人）、删除（仅本人）
/// - 超级管理员可见所有用户会话，可按用户筛选（默认仅见自己的）
class ChatPage extends ConsumerStatefulWidget {
  const ChatPage({super.key});

  @override
  ConsumerState<ChatPage> createState() => _ChatPageState();
}

class _ChatPageState extends ConsumerState<ChatPage> {
  List<ChatSessionData> _sessions = const [];
  bool _loading = true;
  String? _error;

  /// 超管用户筛选：me-仅看自己 / all-全部用户 / 具体用户 ID
  String _filter = 'me';
  List<SysUserItem> _users = const [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final auth = ref.read(authControllerProvider);
    try {
      // 超管：仅看自己时显式传本人 ID（否则管理员身份默认返回全部会话）；指定用户时传其 ID；全部用户不传
      String? userId;
      if (auth.isSuperAdmin) {
        if (_filter == 'me') {
          userId = '${auth.userInfo?.id ?? ''}';
        } else if (_filter != 'all') {
          userId = _filter;
        }
      }
      final result = await ChatSessionRepository.list(page: 1, pageSize: 100, userId: userId);
      if (!mounted) return;
      setState(() => _sessions = result.list);
      // 本人视角无任何会话时自动创建一个空白会话并进入对话页（后端幂等：单个用户最多一个空白会话），
      // 避免用户一进来就需要手动执行一次新建会话
      final ownView = !auth.isSuperAdmin || _filter == 'me';
      if (ownView && result.list.isEmpty) {
        await _autoCreateAndEnter();
        return;
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  /// 自动创建一个空白会话并直接进入对话页（重复触发时后端复用已有空白会话）
  Future<void> _autoCreateAndEnter() async {
    try {
      final session = await ChatSessionRepository.create();
      if (!mounted) return;
      setState(() {
        _sessions = [session, ..._sessions];
        _loading = false;
      });
      _openSession(session);
    } on ApiException {
      // 自动创建失败不阻塞列表页，用户仍可手动点击「新对话」
      if (mounted) setState(() => _loading = false);
    }
  }

  /// 超管筛选用用户列表
  Future<void> _loadUsers() async {
    if (!ref.read(authControllerProvider).isSuperAdmin) return;
    try {
      final users = await UserRepository.list(page: 1, pageSize: 100);
      if (mounted) setState(() => _users = users);
    } on ApiException {
      // 用户列表加载失败不阻塞会话列表
    }
  }

  /// 进入新会话（不带 sessionId，对话页发送首条消息时自动落库）
  void _openNewChat() {
    context.push(RoutePaths.chatSession);
  }

  /// 打开已有会话（回看历史）
  void _openSession(ChatSessionData s) {
    context.push('${RoutePaths.chatSession}?sessionId=${s.id}');
  }

  Future<void> _rename(ChatSessionData s) async {
    final controller = TextEditingController(text: s.title);
    final title = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('重命名会话'),
        content: TextField(
          controller: controller,
          autofocus: true,
          maxLength: 200,
          decoration: const InputDecoration(hintText: '请输入新的会话标题'),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('取消'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, controller.text.trim()),
            child: const Text('保存'),
          ),
        ],
      ),
    );
    if (title == null || title.isEmpty) return;
    try {
      await ChatSessionRepository.rename(s.id, title);
      await _load();
    } on ApiException catch (e) {
      _showSnack(e.message);
    }
  }

  Future<void> _delete(ChatSessionData s) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('删除会话'),
        content: Text('确认删除会话「${s.title}」？删除后其消息历史将不可恢复。'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('取消'),
          ),
          FilledButton(
            style: FilledButton.styleFrom(
              backgroundColor: Theme.of(context).colorScheme.error,
            ),
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('删除'),
          ),
        ],
      ),
    );
    if (ok != true) return;
    try {
      await ChatSessionRepository.remove(s.id);
      await _load();
    } on ApiException catch (e) {
      _showSnack(e.message);
    }
  }

  void _showSnack(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(message)));
  }

  /// 会话时间展示（MM-dd HH:mm）
  String _formatTime(String time) {
    final dt = DateTime.tryParse(time);
    if (dt == null) return '';
    String pad(int n) => n.toString().padLeft(2, '0');
    return '${pad(dt.month)}-${pad(dt.day)} ${pad(dt.hour)}:${pad(dt.minute)}';
  }

  @override
  Widget build(BuildContext context) {
    final isSuperAdmin = ref.watch(authControllerProvider).isSuperAdmin;
    if (isSuperAdmin && _users.isEmpty) _loadUsers();
    return Scaffold(
      appBar: AppBar(
        title: const Text('AI 对话'),
        actions: [
          TextButton.icon(
            onPressed: _openNewChat,
            icon: const Icon(Icons.add_comment_outlined, size: 20),
            label: const Text('新对话'),
          ),
        ],
      ),
      body: Column(
        children: [
          // 超级管理员：按用户筛选（默认仅见自己的会话）
          if (isSuperAdmin)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 4, 16, 4),
              child: Row(
                children: [
                  Text(
                    '筛选用户',
                    style: TextStyle(fontSize: 13, color: Colors.grey.shade600),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: DropdownButton<String>(
                      value: _filter,
                      isExpanded: true,
                      underline: const SizedBox.shrink(),
                      items: [
                        const DropdownMenuItem(value: 'me', child: Text('仅看自己')),
                        const DropdownMenuItem(value: 'all', child: Text('全部用户')),
                        for (final u in _users)
                          DropdownMenuItem(value: '${u.id}', child: Text(u.username)),
                      ],
                      onChanged: (v) {
                        if (v == null || v == _filter) return;
                        setState(() => _filter = v);
                        _load();
                      },
                    ),
                  ),
                ],
              ),
            ),
          Expanded(child: _buildBody(isSuperAdmin)),
        ],
      ),
    );
  }

  Widget _buildBody(bool isSuperAdmin) {
    if (_loading) return const LoadingView(text: '加载会话中...');
    if (_error != null) {
      return ErrorView(
        message: _error!,
        onRetry: () {
          _error = null;
          _load();
        },
      );
    }
    if (_sessions.isEmpty) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.chat_bubble_outline, size: 56, color: Colors.grey.shade300),
            const SizedBox(height: 12),
            Text(
              '暂无会话，点击右上角「新对话」开始',
              style: TextStyle(color: Colors.grey.shade500, fontSize: 13),
            ),
            const SizedBox(height: 16),
            FilledButton.tonalIcon(
              onPressed: _openNewChat,
              icon: const Icon(Icons.add_comment_outlined, size: 18),
              label: const Text('新对话'),
            ),
          ],
        ),
      );
    }
    return ListView.separated(
      padding: const EdgeInsets.symmetric(vertical: 4),
      itemCount: _sessions.length,
      separatorBuilder: (_, _) => Divider(height: 1, indent: 16, color: Colors.grey.shade100),
      itemBuilder: (context, index) {
        final s = _sessions[index];
        return ListTile(
          leading: Icon(
            Icons.chat_bubble_outline,
            color: Theme.of(context).colorScheme.primary,
          ),
          title: Text(
            s.title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w500),
          ),
          subtitle: Text(
            [
              if (isSuperAdmin && (s.username?.isNotEmpty ?? false)) '@${s.username}',
              '${s.messageCount} 条',
              _formatTime(s.lastMessageAt ?? s.createdAt),
            ].join(' · '),
            style: TextStyle(fontSize: 12, color: Colors.grey.shade500),
          ),
          trailing: PopupMenuButton<String>(
            onSelected: (action) {
              if (action == 'rename') {
                _rename(s);
              } else if (action == 'delete') {
                _delete(s);
              }
            },
            itemBuilder: (context) => const [
              PopupMenuItem(value: 'rename', child: Text('重命名')),
              PopupMenuItem(value: 'delete', child: Text('删除')),
            ],
          ),
          onTap: () => _openSession(s),
        );
      },
    );
  }
}
