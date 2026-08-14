import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:pull_to_refresh/pull_to_refresh.dart';

import '../../core/network/api_exception.dart';
import '../../core/utils/format.dart';
import '../../data/models/ai/stats.dart';
import '../../data/repositories/ai/stats_repository.dart';
import '../../shared/widgets/error_view.dart';
import '../../shared/widgets/loading_view.dart';

/// 统计看板（总览 + 三指标趋势）
class StatsPage extends ConsumerStatefulWidget {
  const StatsPage({super.key});

  @override
  ConsumerState<StatsPage> createState() => _StatsPageState();
}

class _StatsPageState extends ConsumerState<StatsPage> {
  final _refreshController = RefreshController();
  StatsSummaryData? _summary;
  Map<String, StatsTrendData> _trends = {};
  int _days = 7;
  bool _loading = true;
  String? _error;

  static const _metrics = [
    (EventMetric.chat, '对话次数', Icons.chat_bubble_outline, Color(0xFF7C5CFC)),
    (EventMetric.webSearch, '联网搜索', Icons.public, Color(0xFF3A8BFF)),
    (EventMetric.kbSearch, '知识库检索', Icons.travel_explore, Color(0xFF0B8BC4)),
  ];

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _refreshController.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = _summary == null;
      _error = null;
    });
    try {
      final summary = await StatsRepository.summary();
      final trendResults = await Future.wait([
        for (final (metric, _, _, _) in _metrics)
          StatsRepository.trend(metric, _days),
      ]);
      if (mounted) {
        setState(() {
          _summary = summary;
          _trends = {
            for (var i = 0; i < _metrics.length; i++) _metrics[i].$1: trendResults[i],
          };
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      _refreshController.refreshCompleted();
      if (mounted) setState(() => _loading = false);
    }
  }

  void _changeDays(int days) {
    if (days == _days) return;
    setState(() => _days = days);
    _load();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('统计看板'),
        actions: [
          SegmentedButton<int>(
            segments: const [
              ButtonSegment(value: 7, label: Text('近 7 天')),
              ButtonSegment(value: 30, label: Text('近 30 天')),
            ],
            selected: {_days},
            style: ButtonStyle(
              visualDensity: VisualDensity.compact,
              textStyle: WidgetStatePropertyAll(TextStyle(fontSize: 12)),
            ),
            onSelectionChanged: (s) => _changeDays(s.first),
          ),
          const SizedBox(width: 12),
        ],
      ),
      body: _buildBody(),
    );
  }

  Widget _buildBody() {
    if (_loading) return const LoadingView(text: '加载中...');
    if (_error != null && _summary == null) {
      return ErrorView(message: _error!, onRetry: _load);
    }
    final summary = _summary!;
    final snapshot = summary.snapshot;
    final event = summary.event;

    return SmartRefresher(
      controller: _refreshController,
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          // 事件总览
          Row(
            children: [
              _statCard('对话次数', event.chatTotal, const Color(0xFF7C5CFC), Icons.chat_bubble_outline),
              const SizedBox(width: 10),
              _statCard('联网搜索', event.webSearchTotal, const Color(0xFF3A8BFF), Icons.public),
              const SizedBox(width: 10),
              _statCard('知识库检索', event.kbSearchTotal, const Color(0xFF0B8BC4), Icons.travel_explore),
            ],
          ),
          const SizedBox(height: 20),

          // 资源快照
          _sectionTitle('资源概览'),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Wrap(
                spacing: 24,
                runSpacing: 14,
                children: [
                  _snapshotItem('知识库', '${snapshot.kbTotal}（用户 ${snapshot.kbUser} / 共享 ${snapshot.kbShared}）'),
                  _snapshotItem('文档', '${snapshot.documentTotal}（成功 ${snapshot.documentSuccess} / 失败 ${snapshot.documentFailed} / 解析中 ${snapshot.documentParsing}）'),
                  _snapshotItem('文档容量', formatBytes(snapshot.documentSizeTotal)),
                  _snapshotItem('模型配置', '${snapshot.modelConfigTotal}（用户 ${snapshot.modelConfigUser} / 共享 ${snapshot.modelConfigShared}）'),
                  _snapshotItem('AI 配置', '${snapshot.chatConfigTotal}'),
                  _snapshotItem('长期记忆', '${snapshot.memoryTotal}'),
                  _snapshotItem('联网搜索配置', '${snapshot.webSearchConfigTotal}（用户 ${snapshot.webSearchConfigUser} / 共享 ${snapshot.webSearchConfigShared}）'),
                  _snapshotItem('操作日志', '${snapshot.operLogTotal}'),
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),

          // 趋势图
          for (final (metric, label, icon, color) in _metrics) ...[
            _sectionTitle(label),
            _TrendChart(
              data: _trends[metric]?.list ?? const [],
              color: color,
              icon: icon,
            ),
            const SizedBox(height: 20),
          ],
        ],
      ),
    );
  }

  Widget _sectionTitle(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Text(text, style: TextStyle(fontSize: 15, fontWeight: FontWeight.w600, color: Colors.grey.shade800)),
    );
  }

  Widget _statCard(String label, int value, Color color, IconData icon) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: Colors.grey.shade200),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(icon, color: color, size: 20),
            const SizedBox(height: 8),
            Text('$value', style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w700)),
            const SizedBox(height: 2),
            Text(label, style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
          ],
        ),
      ),
    );
  }

  Widget _snapshotItem(String label, String value) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: TextStyle(fontSize: 12, color: Colors.grey.shade500)),
        const SizedBox(height: 2),
        Text(value, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
      ],
    );
  }
}

/// 趋势柱状图（自绘，避免额外图表依赖）
class _TrendChart extends StatelessWidget {
  final List<TrendPoint> data;
  final Color color;
  final IconData icon;

  const _TrendChart({required this.data, required this.color, required this.icon});

  @override
  Widget build(BuildContext context) {
    if (data.isEmpty) {
      return Card(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Center(child: Text('暂无数据', style: TextStyle(color: Colors.grey.shade500))),
        ),
      );
    }
    final maxCount = data.fold<int>(0, (m, e) => e.count > m ? e.count : m);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(icon, size: 16, color: color),
                const SizedBox(width: 6),
                Text(
                  '共 ${data.fold<int>(0, (m, e) => m + e.count)} 次',
                  style: TextStyle(fontSize: 12, color: Colors.grey.shade600),
                ),
              ],
            ),
            const SizedBox(height: 12),
            SizedBox(
              height: 140,
              child: CustomPaint(
                size: Size.infinite,
                painter: _BarChartPainter(data: data, color: color, maxCount: maxCount),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _BarChartPainter extends CustomPainter {
  final List<TrendPoint> data;
  final Color color;
  final int maxCount;

  _BarChartPainter({required this.data, required this.color, required this.maxCount});

  @override
  void paint(Canvas canvas, Size size) {
    if (data.isEmpty) return;
    const labelSpace = 20.0;
    final chartHeight = size.height - labelSpace;
    final gap = size.width / data.length;
    final barWidth = gap * 0.55;

    final gridPaint = Paint()
      ..color = Colors.grey.shade200
      ..strokeWidth = 1;
    final maxY = maxCount == 0 ? 1 : maxCount.toDouble();
    final labelStyle = TextStyle(fontSize: 9, color: Colors.grey.shade500);

    for (var i = 0; i < 4; i++) {
      final y = chartHeight * i / 3;
      canvas.drawLine(Offset(0, y), Offset(size.width, y), gridPaint);
    }

    for (var i = 0; i < data.length; i++) {
      final point = data[i];
      final barHeight = chartHeight * (point.count / maxY).clamp(0.02, 1.0);
      final left = i * gap + (gap - barWidth) / 2;
      final top = chartHeight - barHeight;

      final rect = RRect.fromRectAndRadius(
        Rect.fromLTWH(left, top, barWidth, barHeight),
        const Radius.circular(3),
      );
      canvas.drawRRect(rect, Paint()..color = color.withValues(alpha: 0.75));

      // 数值
      final valuePainter = TextPainter(
        text: TextSpan(text: '${point.count}', style: TextStyle(fontSize: 9, color: Colors.grey.shade700)),
        textDirection: TextDirection.ltr,
      )..layout();
      valuePainter.paint(
        canvas,
        Offset(left + (barWidth - valuePainter.width) / 2, (top - valuePainter.height).clamp(0.0, double.infinity)),
      );

      // 日期标签（间隔采样，避免拥挤）
      if (data.length <= 7 || i % 2 == 0) {
        final dateText = point.date.length >= 10 ? point.date.substring(5, 10) : point.date;
        final labelPainter = TextPainter(
          text: TextSpan(text: dateText, style: labelStyle),
          textDirection: TextDirection.ltr,
        )..layout();
        labelPainter.paint(
          canvas,
          Offset(left + (barWidth - labelPainter.width) / 2, chartHeight + 4),
        );
      }
    }
  }

  @override
  bool shouldRepaint(covariant _BarChartPainter oldDelegate) =>
      oldDelegate.data != data || oldDelegate.color != color;
}
