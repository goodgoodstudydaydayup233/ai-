/// 应用全局配置
///
/// 后端接口地址可通过 --dart-define 注入，便于多环境切换：
/// ```bash
/// flutter run --dart-define=API_BASE_URL=http://192.168.1.100:3000/dev-api
/// flutter build apk --dart-define=API_BASE_URL=https://api.example.com/prod-api
/// ```
class AppConfig {
  AppConfig._();

  /// API 基础地址（NestJS 网关，需包含环境前缀 dev-api / prod-api）
  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:3000/dev-api',
  );

  /// 连接超时（毫秒）
  static const int connectTimeout = 15000;

  /// 接收超时（毫秒）
  static const int receiveTimeout = 60000;

  /// 文件上传超时（毫秒）
  static const int uploadTimeout = 120000;
}
