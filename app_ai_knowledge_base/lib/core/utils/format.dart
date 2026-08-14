import 'package:intl/intl.dart';

/// 字节数格式化：1024 → "1.0 KB"
String formatBytes(num? bytes) {
  if (bytes == null || bytes <= 0) return '0 B';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  var i = 0;
  var v = bytes.toDouble();
  while (v >= 1024 && i < units.length - 1) {
    v /= 1024;
    i++;
  }
  final digits = (i == 0 || v >= 100) ? 0 : 1;
  return '${v.toStringAsFixed(digits)} ${units[i]}';
}

/// 时间格式化（兼容 "2026-08-12 10:00:00" 与 ISO8601）
String formatDate(dynamic value, {String pattern = 'yyyy-MM-dd HH:mm'}) {
  if (value == null || value.toString().isEmpty) return '-';
  final time = DateTime.tryParse(value.toString());
  if (time == null) return value.toString();
  return DateFormat(pattern).format(time.toLocal());
}

/// 仅日期
String formatDay(dynamic value) => formatDate(value, pattern: 'yyyy-MM-dd');
