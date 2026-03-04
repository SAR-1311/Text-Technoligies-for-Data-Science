import 'dart:ui';

class GraphNode {
  final String dreamId;
  final String snippet;
  final double similarity; // root = 1.0, related nodes = [0.0, 1.0]
  final bool isRoot;
  final bool isNsfw;

  // Mutable physics state — updated every animation tick
  Offset position;
  Offset velocity;
  double opacity; // 0.0–1.0, animated on entrance and pivot

  GraphNode({
    required this.dreamId,
    required this.snippet,
    required this.similarity,
    required this.isRoot,
    required this.position,
    this.isNsfw = false,
    this.velocity = Offset.zero,
    this.opacity = 0.0,
  });

  String get shortId => dreamId.length > 8 ? dreamId.substring(0, 8) : dreamId;

  double get radius => isRoot ? 50.0 : 35.0;
}
