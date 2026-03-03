import 'dart:ui';

class GraphNode {
  final String dreamId;
  final String snippet;
  final double similarity;
  final bool isRoot;

  Offset position;
  Offset velocity;
  double opacity;

  GraphNode({
    required this.dreamId,
    required this.snippet,
    required this.similarity,
    required this.isRoot,
    required this.position,
    this.velocity = Offset.zero,
    this.opacity = 0.0,
  });

  String get shortId => dreamId.length > 8 ? dreamId.substring(0, 8) : dreamId;

  double get radius => isRoot ? 50.0 : 35.0;
}
