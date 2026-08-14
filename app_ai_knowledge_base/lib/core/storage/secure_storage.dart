import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// 安全存储（Token 等敏感信息）
///
/// 原生平台使用 flutter_secure_storage（Keychain / Keystore / DPAPI 等系统安全存储）；
/// Web 平台其实现依赖 WebCrypto（需安全上下文），读取 / 写入失败时回退到
/// shared_preferences（localStorage），保证 `flutter run -d chrome` 可正常调试。
class SecureStorage {
  SecureStorage._();

  static const FlutterSecureStorage _storage = FlutterSecureStorage(
    aOptions: AndroidOptions(encryptedSharedPreferences: true),
  );

  static Future<String?> read(String key) async {
    if (kIsWeb) return _readWeb(key);
    return _storage.read(key: key);
  }

  static Future<void> write(String key, String value) async {
    if (kIsWeb) return _writeWeb(key, value);
    return _storage.write(key: key, value: value);
  }

  static Future<void> delete(String key) async {
    if (kIsWeb) return _deleteWeb(key);
    return _storage.delete(key: key);
  }

  // ===== Web 实现（优先安全存储，异常回退 localStorage）=====

  static Future<String?> _readWeb(String key) async {
    try {
      return await _storage.read(key: key);
    } catch (_) {
      final prefs = await SharedPreferences.getInstance();
      return prefs.getString(key);
    }
  }

  static Future<void> _writeWeb(String key, String value) async {
    try {
      await _storage.write(key: key, value: value);
    } catch (_) {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(key, value);
    }
  }

  static Future<void> _deleteWeb(String key) async {
    try {
      await _storage.delete(key: key);
    } catch (_) {
      final prefs = await SharedPreferences.getInstance();
      await prefs.remove(key);
    }
  }
}
