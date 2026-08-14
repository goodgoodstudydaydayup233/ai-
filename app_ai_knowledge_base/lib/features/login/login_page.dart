import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:go_router/go_router.dart';

import '../../core/network/api_exception.dart';
import '../../data/providers/auth_providers.dart';
import '../../data/repositories/auth_repository.dart';
import '../../router/route_paths.dart';

/// 登录页（账号密码来源于 web-admin 后台用户体系，支持验证码）
class LoginPage extends ConsumerStatefulWidget {
  const LoginPage({super.key});

  @override
  ConsumerState<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends ConsumerState<LoginPage> {
  final _usernameController = TextEditingController();
  final _passwordController = TextEditingController();
  final _captchaController = TextEditingController();
  bool _obscure = true;
  String? _captchaImage;
  String? _captchaKey;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadCaptcha();
  }

  @override
  void dispose() {
    _usernameController.dispose();
    _passwordController.dispose();
    _captchaController.dispose();
    super.dispose();
  }

  /// 获取验证码（后端关闭验证码时 data 为空）
  Future<void> _loadCaptcha() async {
    try {
      final captcha = await AuthRepository.getCaptcha();
      if (!mounted) return;
      setState(() {
        _captchaImage = (captcha?.image?.isNotEmpty ?? false) ? captcha!.image : null;
        _captchaKey = _captchaImage == null ? null : captcha?.key;
      });
    } on ApiException {
      // 验证码获取失败不阻塞登录
    }
  }

  Future<void> _login() async {
    final username = _usernameController.text.trim();
    final password = _passwordController.text;
    if (username.isEmpty || password.isEmpty) {
      setState(() => _error = '请输入用户名和密码');
      return;
    }
    if (_captchaImage != null && _captchaController.text.trim().isEmpty) {
      setState(() => _error = '请输入验证码');
      return;
    }
    setState(() => _error = null);
    try {
      await ref.read(authControllerProvider.notifier).login(
            username: username,
            password: password,
            captcha: _captchaImage == null ? null : _captchaController.text.trim(),
            captchaKey: _captchaKey,
          );
      if (mounted) context.go(RoutePaths.home);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _error = e.message);
      // 登录失败刷新验证码
      _captchaController.clear();
      _loadCaptcha();
    }
  }

  Widget _buildCaptcha() {
    final image = _captchaImage;
    if (image == null) return const SizedBox.shrink();
    Widget content;
    if (image.startsWith('data:image/svg+xml;base64,')) {
      final bytes = base64Decode(image.substring('data:image/svg+xml;base64,'.length));
      content = SvgPicture.string(utf8.decode(bytes), width: 104, height: 38);
    } else if (image.startsWith('data:')) {
      final comma = image.indexOf(',');
      final bytes = base64Decode(image.substring(comma + 1));
      content = Image.memory(bytes, width: 104, height: 38, fit: BoxFit.contain);
    } else {
      content = SvgPicture.string(image, width: 104, height: 38);
    }
    return GestureDetector(onTap: _loadCaptcha, child: content);
  }

  @override
  Widget build(BuildContext context) {
    final loading = ref.watch(authControllerProvider.select((s) => s.loading));
    final scheme = Theme.of(context).colorScheme;

    return Scaffold(
      body: Container(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [
              scheme.primary.withValues(alpha: 0.10),
              const Color(0xFFF5F6FA),
            ],
          ),
        ),
        child: SafeArea(
          // 内容整体垂直居中：空间充足时居中，屏幕过小时可滚动
          child: LayoutBuilder(
            builder: (context, constraints) => SingleChildScrollView(
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: constraints.maxHeight),
                child: IntrinsicHeight(
                  child: Padding(
                    padding: const EdgeInsets.symmetric(horizontal: 24),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        const Spacer(flex: 2),
                        // 品牌区（父级 Column 为 stretch，需用 Center 保持 72×72 圆角正方形）
                        Center(
                          child: Container(
                            width: 72,
                            height: 72,
                            alignment: Alignment.center,
                            decoration: BoxDecoration(
                              gradient: LinearGradient(
                                colors: [scheme.primary, scheme.primary.withValues(alpha: 0.7)],
                                begin: Alignment.topLeft,
                                end: Alignment.bottomRight,
                              ),
                              borderRadius: BorderRadius.circular(20),
                              boxShadow: [
                                BoxShadow(
                                  color: scheme.primary.withValues(alpha: 0.25),
                                  blurRadius: 18,
                                  offset: const Offset(0, 8),
                                ),
                              ],
                            ),
                            child: const Icon(Icons.auto_awesome, color: Colors.white, size: 38),
                          ),
                        ),
                        const SizedBox(height: 18),
                        const Text(
                          'AI 知识库',
                          textAlign: TextAlign.center,
                          style: TextStyle(fontSize: 26, fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 8),
                        Text(
                          '登录后使用 AI 对话与知识库能力',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.grey.shade600, fontSize: 13),
                        ),
                        const SizedBox(height: 28),
                        // 登录卡片
                        Card(
                          elevation: 0,
                          color: Colors.white,
                          shape: RoundedRectangleBorder(
                            borderRadius: BorderRadius.circular(16),
                            side: BorderSide(color: Colors.grey.shade200),
                          ),
                          child: Padding(
                            padding: const EdgeInsets.fromLTRB(20, 24, 20, 20),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                TextField(
                                  controller: _usernameController,
                                  decoration: const InputDecoration(
                                    labelText: '用户名',
                                    prefixIcon: Icon(Icons.person_outline),
                                    border: OutlineInputBorder(),
                                    contentPadding: EdgeInsets.symmetric(horizontal: 12, vertical: 14),
                                  ),
                                  textInputAction: TextInputAction.next,
                                ),
                                const SizedBox(height: 14),
                                TextField(
                                  controller: _passwordController,
                                  obscureText: _obscure,
                                  decoration: InputDecoration(
                                    labelText: '密码',
                                    prefixIcon: const Icon(Icons.lock_outline),
                                    suffixIcon: IconButton(
                                      icon: Icon(_obscure ? Icons.visibility_off : Icons.visibility),
                                      onPressed: () => setState(() => _obscure = !_obscure),
                                    ),
                                    border: const OutlineInputBorder(),
                                    contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 14),
                                  ),
                                  textInputAction: TextInputAction.next,
                                  onSubmitted: (_) => _login(),
                                ),
                                if (_captchaImage != null) ...[
                                  const SizedBox(height: 14),
                                  Row(
                                    children: [
                                      Expanded(
                                        child: TextField(
                                          controller: _captchaController,
                                          decoration: const InputDecoration(
                                            labelText: '验证码',
                                            prefixIcon: Icon(Icons.verified_outlined),
                                            border: OutlineInputBorder(),
                                            contentPadding: EdgeInsets.symmetric(horizontal: 12, vertical: 14),
                                          ),
                                          textInputAction: TextInputAction.done,
                                          onSubmitted: (_) => _login(),
                                        ),
                                      ),
                                      const SizedBox(width: 12),
                                      ClipRRect(
                                        borderRadius: BorderRadius.circular(8),
                                        child: Container(
                                          height: 52,
                                          width: 112,
                                          decoration: BoxDecoration(
                                            color: Colors.grey.shade50,
                                            borderRadius: BorderRadius.circular(8),
                                            border: Border.all(color: Colors.grey.shade300),
                                          ),
                                          alignment: Alignment.center,
                                          child: _buildCaptcha(),
                                        ),
                                      ),
                                    ],
                                  ),
                                ],
                                if (_error != null) ...[
                                  const SizedBox(height: 12),
                                  Text(
                                    _error!,
                                    style: TextStyle(color: scheme.error, fontSize: 13),
                                  ),
                                ],
                                const SizedBox(height: 24),
                                FilledButton(
                                  onPressed: loading ? null : _login,
                                  style: FilledButton.styleFrom(
                                    minimumSize: const Size.fromHeight(48),
                                    shape: RoundedRectangleBorder(
                                      borderRadius: BorderRadius.circular(10),
                                    ),
                                  ),
                                  child: loading
                                      ? const SizedBox(
                                          width: 20,
                                          height: 20,
                                          child: CircularProgressIndicator(
                                            strokeWidth: 2,
                                            color: Colors.white,
                                          ),
                                        )
                                      : const Text('登 录', style: TextStyle(fontSize: 16)),
                                ),
                              ],
                            ),
                          ),
                        ),
                        const Spacer(flex: 3),
                        Text(
                          '账号由系统管理员在后台创建并分配权限',
                          textAlign: TextAlign.center,
                          style: TextStyle(color: Colors.grey.shade500, fontSize: 12),
                        ),
                        const SizedBox(height: 12),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
