import 'package:flutter/material.dart';

/// 居中加载态
class LoadingView extends StatelessWidget {
  final String? text;

  const LoadingView({super.key, this.text});

  @override
  Widget build(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const SizedBox(width: 32, height: 32, child: CircularProgressIndicator(strokeWidth: 3)),
          if (text != null) ...[
            const SizedBox(height: 12),
            Text(text!, style: TextStyle(color: Colors.grey.shade600, fontSize: 13)),
          ],
        ],
      ),
    );
  }
}
