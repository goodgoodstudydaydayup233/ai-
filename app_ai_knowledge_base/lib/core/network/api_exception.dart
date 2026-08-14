import 'package:dio/dio.dart';

/// 业务异常（HTTP 非 2xx / 后端返回非 200 code / 网络错误统一转换）
class ApiException implements Exception {
  final int code;
  final String message;

  const ApiException(this.code, this.message);

  /// 将 Dio 异常转换为可读的业务异常
  factory ApiException.fromDio(DioException e) {
    final resp = e.response;
    if (resp != null) {
      final body = resp.data;
      if (body is Map<String, dynamic>) {
        final msg = (body['msg'] ?? body['message'] ?? body['detail'])?.toString();
        if (msg != null && msg.isNotEmpty) {
          return ApiException(resp.statusCode ?? -1, msg);
        }
      }
      return ApiException(resp.statusCode ?? -1, '请求失败(${resp.statusCode})');
    }
    switch (e.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
        return const ApiException(-1, '网络请求超时，请稍后重试');
      case DioExceptionType.connectionError:
        return const ApiException(-1, '网络连接失败，请检查网络');
      case DioExceptionType.cancel:
        return const ApiException(-1, '请求已取消');
      default:
        return const ApiException(-1, '网络异常，请稍后重试');
    }
  }

  @override
  String toString() => message;
}
