import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'app.dart';
import 'core/network/dio_client.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  // 网络层统一初始化（拦截器注册）
  DioClient.init();
  runApp(const ProviderScope(child: AiKnowledgeApp()));
}
