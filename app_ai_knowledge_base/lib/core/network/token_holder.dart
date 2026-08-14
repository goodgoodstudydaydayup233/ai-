import 'dart:typed_data';

/// 全局 Token 持有器
///
/// 供 Dio 拦截器 / SSE 客户端在无 Widget 上下文中读取 Token；
/// 由 AuthNotifier 在状态变更时同步更新。
class TokenHolder {
  TokenHolder._();

  /// 访问令牌
  static String? accessToken;

  /// 刷新令牌
  static String? refreshToken;

  /// Token 彻底失效（刷新失败）时的回调，用于强制登出
  static void Function()? onTokenInvalid;
}

/// 待上传文件载体（兼容 file_picker 各平台返回）
class UploadFileData {
  final Uint8List bytes;
  final String filename;

  const UploadFileData({required this.bytes, required this.filename});
}
