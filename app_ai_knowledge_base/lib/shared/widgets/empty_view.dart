import 'package:flutter/material.dart';

/// 空态占位
class EmptyView extends StatelessWidget {
  final String text;
  final IconData icon;
  final Widget? action;

  const EmptyView({
    super.key,
    this.text = '暂无数据',
    this.icon = Icons.inbox_outlined,
    this.action,
  });

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 56, color: Colors.grey.shade400),
          const SizedBox(height: 12),
          Text(text, style: TextStyle(color: Colors.grey.shade500, fontSize: 14)),
          if (action != null) ...[const SizedBox(height: 16), action!],
        ],
      ),
    );
  }
}
