import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';

import 'api_exception.dart';
import 'dio_client.dart';
import 'token_holder.dart';

/// SSE（Server-Sent Events）流式客户端
///
/// 用于 AI 对话接口 `/ai/chat/stream`，按事件（`data: {...}\n\n`）逐条回调解析，
/// 复用 [DioClient] 的拦截器（自动携带 Token / 401 刷新）。
///
/// 使用示例：
/// ```dart
/// await SseClient.requestStream(
///   path: '/ai/chat/stream',
///   body: {...},
///   onEvent: (event) => print(event),
///   cancelToken: cancelToken,
/// );
/// ```
class SseClient {
  SseClient._();

  static Future<void> requestStream({
    required String path,
    required Map<String, dynamic> body,
    required void Function(Map<String, dynamic> event) onEvent,
    CancelToken? cancelToken,
    String? accessToken,
  }) async {
    final token = accessToken ?? TokenHolder.accessToken;
    try {
      final response = await DioClient.dio.post<ResponseBody>(
        path,
        data: body,
        options: Options(
          responseType: ResponseType.stream,
          // 流式响应不设接收超时，避免长对话中途断开
          receiveTimeout: const Duration(hours: 12),
          headers: {
            'Content-Type': Headers.jsonContentType,
            if (token != null && token.isNotEmpty) 'Authorization': 'Bearer $token',
          },
        ),
        cancelToken: cancelToken,
      );
      await _handleEvents(response.data, onEvent);
    } on DioException catch (e) {
      // 非 2xx（如网关/Python 返回的"模型配置不存在或未启用"）：
      // 读取流式错误响应体中的业务信息，避免把原始 DioException 抛给 UI
      throw await _extractErrorMessage(e);
    }
  }

  /// 解析 SSE 流，逐条回调事件
  static Future<void> _handleEvents(
    ResponseBody? data,
    void Function(Map<String, dynamic> event) onEvent,
  ) async {
    final stream = data?.stream;
    if (stream == null) return;

    const decoder = Utf8Decoder();
    var buffer = '';

    await for (final chunk in stream) {
      buffer += decoder.convert(chunk);
      var sepIndex = buffer.indexOf('\n\n');
      // 按空行分隔逐条解析 SSE 事件
      while (sepIndex != -1) {
        final rawEvent = buffer.substring(0, sepIndex);
        buffer = buffer.substring(sepIndex + 2);

        final dataLine = rawEvent
            .split('\n')
            .where((line) => line.startsWith('data:'))
            .join()
            .substring(5)
            .trim();

        if (dataLine == '[DONE]') return;
        if (dataLine.isEmpty) {
          sepIndex = buffer.indexOf('\n\n');
          continue;
        }
        try {
          final event = jsonDecode(dataLine) as Map<String, dynamic>;
          onEvent(event);
        } catch (_) {
          // 忽略非法事件行
        }
        sepIndex = buffer.indexOf('\n\n');
      }
    }
  }

  /// 从流式错误响应体中提取业务信息（网关/Python 统一 {code, msg, data}，兼容 {message}/{detail}）
  static Future<ApiException> _extractErrorMessage(DioException e) async {
    final resp = e.response;
    final status = resp?.statusCode;
    final data = resp?.data;
    if (data is ResponseBody) {
      try {
        final bytes = await data.stream.fold<List<int>>(<int>[], (acc, chunk) {
          acc.addAll(chunk);
          return acc;
        });
        final text = utf8.decode(bytes, allowMalformed: true).trim();
        if (text.isNotEmpty) {
          try {
            final json = jsonDecode(text);
            if (json is Map<String, dynamic>) {
              final msg = (json['msg'] ?? json['message'] ?? json['detail'])?.toString();
              if (msg != null && msg.isNotEmpty) {
                return ApiException(status ?? -1, msg);
              }
            }
          } catch (_) {
            // 非 JSON 错误体，直接使用原始文本
          }
          return ApiException(status ?? -1, text);
        }
      } catch (_) {
        // 读取流失败，退回默认转换
      }
    }
    return ApiException.fromDio(e);
  }
}
