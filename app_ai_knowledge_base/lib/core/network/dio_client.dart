import 'dart:async';

import 'package:dio/dio.dart';

import '../config/app_config.dart';
import 'api_exception.dart';
import 'token_holder.dart';

/// Dio 统一网络客户端
///
/// - 自动注入 Bearer Token；
/// - 401 自动刷新 Token 并重放请求；
/// - 统一解包后端 { code, msg, data } 结构并做业务异常转换；
/// - 提供 JSON / 上传 / 下载三类能力。
class DioClient {
  DioClient._();

  static final Dio dio = Dio(
    BaseOptions(
      baseUrl: AppConfig.apiBaseUrl,
      connectTimeout: Duration(milliseconds: AppConfig.connectTimeout),
      receiveTimeout: Duration(milliseconds: AppConfig.receiveTimeout),
    ),
  );

  static bool _initialized = false;

  /// 统一初始化（注册拦截器），幂等，在 main() 中调用
  static void init() {
    if (_initialized) return;
    _initialized = true;
    dio.interceptors.add(_AuthInterceptor());
    if (const bool.fromEnvironment('LOG_REQUESTS', defaultValue: true)) {
      dio.interceptors.add(
        LogInterceptor(requestBody: true, responseBody: false, requestHeader: false),
      );
    }
  }

  // ==================== 通用请求 ====================

  static Future<T?> get<T>(
    String path, {
    Map<String, dynamic>? queryParameters,
    T Function(dynamic json)? decoder,
  }) =>
      _request('GET', path, queryParameters: queryParameters, decoder: decoder);

  static Future<T?> post<T>(
    String path, {
    Object? data,
    Map<String, dynamic>? queryParameters,
    T Function(dynamic json)? decoder,
  }) =>
      _request('POST', path, data: data, queryParameters: queryParameters, decoder: decoder);

  static Future<T?> put<T>(
    String path, {
    Object? data,
    T Function(dynamic json)? decoder,
  }) =>
      _request('PUT', path, data: data, decoder: decoder);

  static Future<T?> delete<T>(
    String path, {
    Object? data,
    T Function(dynamic json)? decoder,
  }) =>
      _request('DELETE', path, data: data, decoder: decoder);

  static Future<T?> _request<T>(
    String method,
    String path, {
    Object? data,
    Map<String, dynamic>? queryParameters,
    T Function(dynamic json)? decoder,
  }) async {
    try {
      final response = await dio.request<dynamic>(
        path,
        data: data,
        queryParameters: queryParameters,
        options: Options(method: method),
      );
      final payload = _unwrap(response.data);
      if (decoder != null) return decoder(payload);
      if (payload == null) return null; // 后端 data 为 null（如验证码关闭）时避免 as 强转崩溃
      return payload as T;
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  /// 解包后端统一响应结构 { code, msg, data }
  static dynamic _unwrap(dynamic body) {
    if (body is Map<String, dynamic> && body.containsKey('code')) {
      final code = body['code'];
      if (code == 200) return body['data'];
      throw ApiException(code is int ? code : -1, body['msg']?.toString() ?? '请求失败');
    }
    return body;
  }

  // ==================== 文件上传 ====================

  static Future<T?> upload<T>(
    String path, {
    required UploadFileData file,
    String fieldName = 'file',
    T Function(dynamic json)? decoder,
  }) async {
    final formData = FormData.fromMap({
      fieldName: MultipartFile.fromBytes(file.bytes, filename: file.filename),
    });
    try {
      final response = await dio.post<dynamic>(
        path,
        data: formData,
        options: Options(
          contentType: Headers.multipartFormDataContentType,
          sendTimeout: Duration(milliseconds: AppConfig.uploadTimeout),
        ),
      );
      final payload = _unwrap(response.data);
      if (decoder != null) return decoder(payload);
      if (payload == null) return null;
      return payload as T;
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }

  // ==================== 文件下载 ====================

  static Future<List<int>> downloadBytes(String path) async {
    try {
      final response = await dio.get<List<int>>(
        path,
        options: Options(responseType: ResponseType.bytes),
      );
      return response.data ?? <int>[];
    } on DioException catch (e) {
      throw ApiException.fromDio(e);
    }
  }
}

/// 认证拦截器：注入 Token / 401 自动刷新重放
class _AuthInterceptor extends Interceptor {
  bool _refreshing = false;
  final List<Completer<String?>> _waiters = [];

  static bool _isAuthPath(String path) =>
      path.startsWith('/auth/login') ||
      path.startsWith('/auth/refresh') ||
      path.startsWith('/captcha');

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    final token = TokenHolder.accessToken;
    if (token != null && token.isNotEmpty && !_isAuthPath(options.path)) {
      options.headers['Authorization'] = 'Bearer $token';
    }
    handler.next(options);
  }

  @override
  void onError(DioException err, ErrorInterceptorHandler handler) {
    final path = err.requestOptions.path;
    final refreshToken = TokenHolder.refreshToken;
    if (err.response?.statusCode == 401 &&
        !_isAuthPath(path) &&
        refreshToken != null &&
        refreshToken.isNotEmpty) {
      _refreshAndRetry(err, handler);
    } else {
      handler.next(err);
    }
  }

  Future<void> _refreshAndRetry(DioException err, ErrorInterceptorHandler handler) async {
    final requestOptions = err.requestOptions;
    try {
      final token = await _tryRefresh();
      if (token == null || token.isEmpty) {
        TokenHolder.onTokenInvalid?.call();
        handler.next(err);
        return;
      }
      final retry = await DioClient.dio.request<dynamic>(
        requestOptions.path,
        data: requestOptions.data,
        queryParameters: requestOptions.queryParameters,
        options: Options(
          method: requestOptions.method,
          headers: {'Authorization': 'Bearer $token'},
        ),
      );
      handler.resolve(retry);
    } catch (_) {
      handler.next(err);
    }
  }

  /// 单飞式刷新：并发 401 只刷新一次
  Future<String?> _tryRefresh() async {
    if (_refreshing) {
      final last = _waiters.isNotEmpty ? _waiters.last.future : null;
      if (last != null) await last;
      return TokenHolder.accessToken;
    }
    _refreshing = true;
    final completer = Completer<String?>();
    _waiters.add(completer);
    try {
      final response = await DioClient.dio.post<dynamic>(
        '/auth/refresh',
        data: {'refreshToken': TokenHolder.refreshToken},
        options: Options(headers: {'Content-Type': Headers.jsonContentType}),
      );
      final body = response.data;
      String? newAccess;
      if (body is Map<String, dynamic> && body['code'] == 200) {
        final data = body['data'] as Map<String, dynamic>? ?? const {};
        newAccess = data['accessToken'] as String?;
        TokenHolder.refreshToken = data['refreshToken'] as String? ?? TokenHolder.refreshToken;
        TokenHolder.accessToken = newAccess;
      }
      completer.complete(newAccess);
      return newAccess;
    } catch (_) {
      completer.complete(null);
      return null;
    } finally {
      _waiters.remove(completer);
      _refreshing = false;
    }
  }
}
