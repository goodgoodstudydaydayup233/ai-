// AI 知识库 App 冒烟测试
//
// 说明：App 启动依赖网络与会话恢复（SecureStorage 平台通道），
// 单元测试环境不提供插件通道，因此此处仅对纯 Dart 工具函数做基础断言。

import 'package:flutter_test/flutter_test.dart';

import 'package:ai_knowledge_base/core/utils/format.dart';

void main() {
  test('formatBytes 格式化字节数', () {
    expect(formatBytes(null), '0 B');
    expect(formatBytes(0), '0 B');
    expect(formatBytes(1024), '1.0 KB');
    expect(formatBytes(5 * 1024 * 1024), '5.0 MB');
  });

  test('formatDate 空值返回占位符', () {
    expect(formatDate(null), '-');
    expect(formatDate(''), '-');
  });
}
