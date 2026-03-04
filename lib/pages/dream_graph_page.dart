import 'dart:math';
import 'package:flutter/material.dart';
import 'package:flutter/scheduler.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import '../models/graph_node.dart';
import '../services/dream_service.dart';
import '../theme/colors.dart';
import '../utils/dream_links.dart';
import '../widgets/liquid_glass_container.dart';
import '../widgets/hover_tap_surface.dart';
import '../widgets/nsfw_badge.dart';
import 'dream_detail_page.dart';

class DreamGraphPage extends StatefulWidget {
  final String dreamId;
  final String initialSnippet;
  final String? searchQuery;
  final bool initialIsNsfw;

  const DreamGraphPage({
    super.key,
    required this.dreamId,
    required this.initialSnippet,
    this.searchQuery,
    this.initialIsNsfw = false,
  });

  @override
  State<DreamGraphPage> createState() => _DreamGraphPageState();
}

class _DreamGraphPageState extends State<DreamGraphPage>
    with TickerProviderStateMixin {
  // ── Graph state ──────────────────────────────────────────────────────────────
  List<GraphNode> _nodes = [];
  GraphNode? _selectedNode;
  GraphNode? _draggedNode;
  Offset _lastTapPos = Offset.zero;
  Size _canvasSize = Size.zero;
  late final Ticker _ticker;

  // ── Loading / error ──────────────────────────────────────────────────────────
  bool _isLoading = true;
  String? _error;
  bool _isPivoting = false;

  // ── Panel analysis state ─────────────────────────────────────────────────────
  bool _isAnalysing = false;

  // ── Physics constants ────────────────────────────────────────────────────────
  static const double _repulsion = 8000.0;
  static const double _springK = 0.04;
  static const double _restLength = 180.0;
  static const double _damping = 0.82;
  static const double _centerForce = 0.0;

  // ─────────────────────────────────────────────────────────────────────────────
  @override
  void initState() {
    super.initState();
    _ticker = createTicker(_onTick)..start();
    _loadGraph(widget.dreamId, widget.initialSnippet);
  }

  @override
  void dispose() {
    _ticker.dispose();
    super.dispose();
  }

  // ── Physics tick ─────────────────────────────────────────────────────────────
  void _onTick(Duration _) {
    if (_nodes.isEmpty || _canvasSize == Size.zero) return;

    final center = Offset(_canvasSize.width / 2, _canvasSize.height / 2);
    final forces = List<Offset>.filled(_nodes.length, Offset.zero);

    // 1. Repulsion — all pairs
    for (int i = 0; i < _nodes.length; i++) {
      for (int j = i + 1; j < _nodes.length; j++) {
        final delta = _nodes[i].position - _nodes[j].position;
        final dist = delta.distance.clamp(1.0, double.infinity);
        final mag = _repulsion / (dist * dist);
        final force = delta / dist * mag;
        forces[i] = forces[i] + force;
        forces[j] = forces[j] - force;
      }
    }

    // 2. Spring attraction — root ↔ each related node, weighted by similarity
    for (int i = 1; i < _nodes.length; i++) {
      final delta = _nodes[i].position - _nodes[0].position;
      final dist = delta.distance.clamp(1.0, double.infinity);
      final stretch = dist - _restLength;
      final mag = _springK * stretch * _nodes[i].similarity;
      final force = delta / dist * mag;
      forces[i] = forces[i] - force;
      forces[0] = forces[0] + force;
    }

    // 3. Centering force on root only
    forces[0] = forces[0] + (center - _nodes[0].position) * _centerForce;

    // 4. Integrate — apply, damp, clamp to canvas (skip dragged node)
    for (int i = 0; i < _nodes.length; i++) {
      if (_nodes[i] == _draggedNode) {
        _nodes[i].velocity = Offset.zero;
        continue;
      }
      _nodes[i].velocity = (_nodes[i].velocity + forces[i]) * _damping;
      _nodes[i].position = _nodes[i].position + _nodes[i].velocity;
      _nodes[i].position = Offset(
        _nodes[i].position.dx.clamp(
          _nodes[i].radius,
          _canvasSize.width - _nodes[i].radius,
        ),
        _nodes[i].position.dy.clamp(
          _nodes[i].radius,
          _canvasSize.height - _nodes[i].radius,
        ),
      );
    }

    // 5. Fade-in opacity
    for (final node in _nodes) {
      if (node.opacity < 1.0) {
        node.opacity = (node.opacity + 0.04).clamp(0.0, 1.0);
      }
    }

    if (mounted) setState(() {});
  }

  // ── Initial positions ─────────────────────────────────────────────────────────
  void _initNodePositions(List<GraphNode> nodes) {
    final center = _canvasSize == Size.zero
        ? const Offset(400, 400)
        : Offset(_canvasSize.width / 2, _canvasSize.height / 2);

    final rng = Random();
    nodes[0].position = center;
    nodes[0].velocity = Offset.zero;
    nodes[0].opacity = 0.0;

    final related = nodes.skip(1).toList();
    for (int i = 0; i < related.length; i++) {
      final angle = (2 * pi * i) / related.length;
      related[i].position = center + Offset(cos(angle) * 40, sin(angle) * 40);
      related[i].velocity = Offset(
        cos(angle) * 60 + rng.nextDouble() * 10 - 5,
        sin(angle) * 60 + rng.nextDouble() * 10 - 5,
      );
      related[i].opacity = 0.0;
    }
  }

  // ── Load graph ────────────────────────────────────────────────────────────────
  Future<void> _loadGraph(String dreamId, String initialSnippet) async {
    final response = await DreamService.findRelatedDreams(dreamId);

    if (response['error'] != null) {
      if (mounted) {
        setState(() {
          _error = response['error'].toString();
          _isLoading = false;
        });
      }
      return;
    }

    final rootNode = GraphNode(
      dreamId: dreamId,
      snippet: (response['root_text'] ?? initialSnippet).toString(),
      similarity: 1.0,
      isRoot: true,
      isNsfw: response['root_nsfw'] == true || widget.initialIsNsfw,
      position: const Offset(400, 400),
    );

    final rawResults = List<Map<String, dynamic>>.from(
      response['results'] ?? [],
    );
    final relatedNodes = rawResults
        .map(
          (r) => GraphNode(
            dreamId: r['dream_id'].toString(),
            snippet: (r['text'] ?? r['snippet'] ?? '').toString(),
            similarity: ((r['similarity'] as num?)?.toDouble() ?? 0.0).clamp(
              0.0,
              1.0,
            ),
            isRoot: false,
            isNsfw: r['nsfw'] == true,
            position: const Offset(400, 400),
          ),
        )
        .toList();

    final allNodes = [rootNode, ...relatedNodes];

    WidgetsBinding.instance.addPostFrameCallback((_) {
      _initNodePositions(allNodes);
      if (mounted) {
        setState(() {
          _nodes = allNodes;
          _isLoading = false;
        });
      }
    });
  }

  // ── Pivot to a new root node ──────────────────────────────────────────────────
  Future<void> _pivotToNode(GraphNode pivotNode) async {
    setState(() {
      _isPivoting = true;
      _selectedNode = null;
      _isLoading = true;
      _error = null;
    });

    // Fade out current nodes over ~8 frames
    for (int frame = 0; frame < 8; frame++) {
      await Future.delayed(const Duration(milliseconds: 16));
      if (!mounted) return;
      setState(() {
        for (final n in _nodes) {
          n.opacity = (n.opacity - 0.13).clamp(0.0, 1.0);
        }
      });
    }

    final response = await DreamService.findRelatedDreams(pivotNode.dreamId);

    if (response['error'] != null) {
      if (mounted) {
        setState(() {
          _error = response['error'].toString();
          _isLoading = false;
          _isPivoting = false;
        });
      }
      return;
    }

    final newRoot = GraphNode(
      dreamId: pivotNode.dreamId,
      snippet: (response['root_text'] ?? pivotNode.snippet).toString(),
      similarity: 1.0,
      isRoot: true,
      isNsfw: response['root_nsfw'] == true || pivotNode.isNsfw,
      position: Offset(_canvasSize.width / 2, _canvasSize.height / 2),
    );

    final rawResults = List<Map<String, dynamic>>.from(
      response['results'] ?? [],
    );
    final newRelated = rawResults
        .map(
          (r) => GraphNode(
            dreamId: r['dream_id'].toString(),
            snippet: (r['text'] ?? r['snippet'] ?? '').toString(),
            similarity: ((r['similarity'] as num?)?.toDouble() ?? 0.0).clamp(
              0.0,
              1.0,
            ),
            isRoot: false,
            isNsfw: r['nsfw'] == true,
            position: Offset(_canvasSize.width / 2, _canvasSize.height / 2),
          ),
        )
        .toList();

    final newNodes = [newRoot, ...newRelated];
    _initNodePositions(newNodes);

    if (mounted) {
      setState(() {
        _nodes = newNodes;
        _isLoading = false;
        _isPivoting = false;
      });
    }
  }

  // ── Tap detection ─────────────────────────────────────────────────────────────
  void _handleTapDown(TapDownDetails details) {
    _lastTapPos = details.localPosition;
  }

  void _handleTap() {
    final pos = _lastTapPos;

    // Root is drawn on top — check it first, then related nodes
    final toCheck = _nodes.isEmpty
        ? <GraphNode>[]
        : [_nodes.first, ..._nodes.skip(1).toList().reversed];

    for (final node in toCheck) {
      if ((pos - node.position).distance <= node.radius + 8) {
        setState(() {
          _selectedNode = node;
          _isAnalysing = false;
        });
        return;
      }
    }

    // Tap on empty canvas — deselect
    setState(() {
      _selectedNode = null;
      _isAnalysing = false;
    });
  }

  // ── Drag detection ────────────────────────────────────────────────────────────
  void _handlePanStart(DragStartDetails details) {
    final pos = details.localPosition;
    final toCheck = _nodes.isEmpty
        ? <GraphNode>[]
        : [_nodes.first, ..._nodes.skip(1).toList().reversed];

    for (final node in toCheck) {
      if ((pos - node.position).distance <= node.radius + 8) {
        _draggedNode = node;
        return;
      }
    }
  }

  void _handlePanUpdate(DragUpdateDetails details) {
    if (_draggedNode == null) return;
    _draggedNode!.position = Offset(
      (_draggedNode!.position.dx + details.delta.dx).clamp(
        _draggedNode!.radius,
        _canvasSize.width - _draggedNode!.radius,
      ),
      (_draggedNode!.position.dy + details.delta.dy).clamp(
        _draggedNode!.radius,
        _canvasSize.height - _draggedNode!.radius,
      ),
    );
  }

  void _handlePanEnd(DragEndDetails details) {
    if (_draggedNode == null) return;
    // Give the released node the fling velocity so it feels physical
    _draggedNode!.velocity = details.velocity.pixelsPerSecond / 60.0;
    _draggedNode = null;
  }

  // ── Analyse selected node ─────────────────────────────────────────────────────
  Future<void> _analyseSelectedNode() async {
    if (_selectedNode == null) return;
    setState(() => _isAnalysing = true);

    final response = await DreamService.analyseDream(_selectedNode!.dreamId);

    if (!mounted) return;
    setState(() => _isAnalysing = false);

    if (response['error'] != null) {
      _showErrorDialog(response['error'].toString());
      return;
    }

    _showAnalysisDialog(
      response['analysis']?.toString() ?? 'No analysis available.',
      response['disclaimer']?.toString(),
    );
  }

  void _showAnalysisDialog(String analysis, String? disclaimer) {
    showDialog(
      context: context,
      builder: (_) => Dialog(
        backgroundColor: Colors.transparent,
        insetPadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 40),
        child: LiquidGlassContainer(
          blur: 20.0,
          backgroundColor: DreamscapeColors.glassDark,
          borderRadius: BorderRadius.circular(24),
          border: Border.all(color: DreamscapeColors.borderSubtle),
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxHeight: 520),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      Icons.psychology_rounded,
                      color: DreamscapeColors.pinkOrchid,
                      size: 20,
                    ),
                    const SizedBox(width: 10),
                    Text(
                      'Dream Analysis',
                      style: GoogleFonts.poppins(
                        fontSize: 18,
                        fontWeight: FontWeight.w600,
                        color: DreamscapeColors.textPrimary,
                      ),
                    ),
                    const Spacer(),
                    IconButton(
                      icon: Icon(
                        Icons.close_rounded,
                        color: DreamscapeColors.textSecondary,
                      ),
                      onPressed: () => Navigator.pop(context),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Expanded(
                  child: SingleChildScrollView(
                    child: MarkdownBody(
                      data: analysis,
                      styleSheet: MarkdownStyleSheet(
                        p: GoogleFonts.inter(
                          fontSize: 14,
                          height: 1.6,
                          color: DreamscapeColors.textPrimary,
                        ),
                        h2: GoogleFonts.poppins(
                          fontSize: 15,
                          fontWeight: FontWeight.w700,
                          color: DreamscapeColors.pinkOrchid,
                        ),
                        h3: GoogleFonts.poppins(
                          fontSize: 14,
                          fontWeight: FontWeight.w600,
                          color: DreamscapeColors.lilac,
                        ),
                        listBullet: GoogleFonts.inter(
                          fontSize: 14,
                          color: DreamscapeColors.amethystSmoke,
                        ),
                      ),
                    ),
                  ),
                ),
                if (disclaimer != null) ...[
                  const SizedBox(height: 12),
                  Text(
                    disclaimer,
                    style: GoogleFonts.inter(
                      fontSize: 11,
                      color: DreamscapeColors.textTertiary,
                      fontStyle: FontStyle.italic,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }

  void _showErrorDialog(String message) {
    showDialog(
      context: context,
      builder: (_) => AlertDialog(
        backgroundColor: DreamscapeColors.surfaceDark,
        title: Text(
          'Error',
          style: TextStyle(color: DreamscapeColors.textPrimary),
        ),
        content: Text(
          message,
          style: TextStyle(color: DreamscapeColors.textSecondary),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: Text(
              'OK',
              style: TextStyle(color: DreamscapeColors.pinkOrchid),
            ),
          ),
        ],
      ),
    );
  }

  // ── Build ─────────────────────────────────────────────────────────────────────
  @override
  Widget build(BuildContext context) {
    final topPad = MediaQuery.of(context).padding.top;

    return Scaffold(
      backgroundColor: DreamscapeColors.background,
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [DreamscapeColors.background, DreamscapeColors.surfaceDark],
          ),
        ),
        child: Stack(
          children: [
            // Back button
            Positioned(top: topPad + 12, left: 16, child: _buildBackButton()),

            // Title + search query subtitle
            Positioned(
              top: topPad + 12,
              left: 0,
              right: 0,
              child: Center(
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      'Dream Connections',
                      style: GoogleFonts.playfairDisplay(
                        fontSize: 20,
                        fontWeight: FontWeight.w600,
                        color: DreamscapeColors.pinkOrchid,
                      ),
                    ),
                    if (widget.searchQuery != null &&
                        widget.searchQuery!.isNotEmpty) ...[
                      const SizedBox(height: 2),
                      Text(
                        'related to "${widget.searchQuery}"',
                        style: GoogleFonts.inter(
                          fontSize: 12,
                          color: DreamscapeColors.textSecondary,
                          fontStyle: FontStyle.italic,
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ),

            // Main content
            Positioned.fill(top: topPad + 60, child: _buildBody()),
          ],
        ),
      ),
    );
  }

  Widget _buildBody() {
    if (_isLoading && _nodes.isEmpty) return _buildLoadingState();
    if (_error != null) return _buildErrorState();

    return Stack(
      children: [
        // Graph canvas
        LayoutBuilder(
          builder: (context, constraints) {
            final newSize = Size(constraints.maxWidth, constraints.maxHeight);
            if (_canvasSize != newSize) {
              WidgetsBinding.instance.addPostFrameCallback((_) {
                if (mounted && _canvasSize != newSize) {
                  setState(() => _canvasSize = newSize);
                }
              });
            }
            return GestureDetector(
              onTapDown: _handleTapDown,
              onTap: _handleTap,
              onPanStart: _handlePanStart,
              onPanUpdate: _handlePanUpdate,
              onPanEnd: _handlePanEnd,
              child: CustomPaint(
                painter: _GraphPainter(
                  nodes: _nodes,
                  selectedNode: _selectedNode,
                ),
                size: newSize,
              ),
            );
          },
        ),

        // Side detail panel
        Positioned(
          top: 0,
          right: 0,
          bottom: 0,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 320),
            curve: Curves.easeOutCubic,
            width: _selectedNode != null ? 300.0 : 0.0,
            child: _selectedNode != null
                ? _buildDetailPanel()
                : const SizedBox.shrink(),
          ),
        ),

        // Pivot loading overlay
        if (_isPivoting)
          Positioned.fill(child: _buildLoadingState(overlay: true)),
      ],
    );
  }

  // ── Loading state ─────────────────────────────────────────────────────────────
  Widget _buildLoadingState({bool overlay = false}) {
    return Container(
      color: overlay
          ? DreamscapeColors.background.withValues(alpha: 0.6)
          : null,
      child: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            _PulsingGlowCircle(),
            const SizedBox(height: 24),
            Text(
              'Finding related dreams…',
              style: GoogleFonts.inter(
                fontSize: 16,
                color: DreamscapeColors.textSecondary,
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── Error state ───────────────────────────────────────────────────────────────
  Widget _buildErrorState() {
    return Center(
      child: LiquidGlassContainer(
        blur: 16,
        backgroundColor: DreamscapeColors.glassMedium,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: DreamscapeColors.borderSubtle),
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.error_outline_rounded,
              color: DreamscapeColors.pinkOrchid,
              size: 36,
            ),
            const SizedBox(height: 16),
            Text(
              _error ?? 'Unknown error',
              textAlign: TextAlign.center,
              style: GoogleFonts.inter(
                fontSize: 14,
                color: DreamscapeColors.textSecondary,
              ),
            ),
            const SizedBox(height: 20),
            _buildActionButton(
              label: 'Retry',
              color: DreamscapeColors.pinkOrchid,
              onTap: () {
                setState(() {
                  _error = null;
                  _isLoading = true;
                });
                _loadGraph(widget.dreamId, widget.initialSnippet);
              },
            ),
          ],
        ),
      ),
    );
  }

  // ── Back button ───────────────────────────────────────────────────────────────
  Widget _buildBackButton() {
    return HoverTapSurface(
      onTap: () => Navigator.pop(context),
      borderRadius: BorderRadius.circular(12),
      child: LiquidGlassContainer(
        blur: 16,
        backgroundColor: DreamscapeColors.glassDark,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: DreamscapeColors.borderSubtle),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              Icons.arrow_back_ios_new_rounded,
              size: 14,
              color: DreamscapeColors.textSecondary,
            ),
            const SizedBox(width: 6),
            Text(
              'Back',
              style: GoogleFonts.inter(
                fontSize: 13,
                fontWeight: FontWeight.w500,
                color: DreamscapeColors.textSecondary,
              ),
            ),
          ],
        ),
      ),
    );
  }

  // ── Detail panel ──────────────────────────────────────────────────────────────
  Widget _buildDetailPanel() {
    final node = _selectedNode!;
    return ClipRect(
      child: LiquidGlassContainer(
        blur: 20.0,
        backgroundColor: DreamscapeColors.glassDark,
        borderRadius: const BorderRadius.only(
          topLeft: Radius.circular(24),
          bottomLeft: Radius.circular(24),
        ),
        border: Border(
          left: BorderSide(color: DreamscapeColors.borderSubtle),
          top: BorderSide(color: DreamscapeColors.borderSubtle),
          bottom: BorderSide(color: DreamscapeColors.borderSubtle),
        ),
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Header
            Row(
              children: [
                Icon(
                  Icons.nights_stay_rounded,
                  color: DreamscapeColors.pinkOrchid,
                  size: 18,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    'Dream ${node.shortId}',
                    style: GoogleFonts.inter(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: DreamscapeColors.textPrimary,
                    ),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                if (node.isNsfw) ...[
                  const SizedBox(width: 8),
                  const NsfwBadge(size: 22),
                ],
                HoverTapSurface(
                  onTap: () => setState(() {
                    _selectedNode = null;
                    _isAnalysing = false;
                  }),
                  borderRadius: BorderRadius.circular(12),
                  child: Icon(
                    Icons.close_rounded,
                    color: DreamscapeColors.textSecondary,
                    size: 18,
                  ),
                ),
              ],
            ),

            const SizedBox(height: 12),

            // Similarity badge (hidden for root node)
            if (!node.isRoot)
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 4,
                ),
                decoration: BoxDecoration(
                  color: DreamscapeColors.dustyGrape.withValues(alpha: 0.3),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(
                    color: DreamscapeColors.lilac.withValues(alpha: 0.3),
                  ),
                ),
                child: Text(
                  '${(node.similarity * 100).toStringAsFixed(1)}% similar',
                  style: GoogleFonts.inter(
                    fontSize: 12,
                    fontWeight: FontWeight.w600,
                    color: DreamscapeColors.lilac,
                  ),
                ),
              ),

            if (!node.isRoot) const SizedBox(height: 12),

            // Snippet
            Expanded(
              child: SingleChildScrollView(
                child: Text(
                  node.snippet.isNotEmpty
                      ? node.snippet
                      : 'No preview available.',
                  style: GoogleFonts.inter(
                    fontSize: 13,
                    height: 1.6,
                    color: DreamscapeColors.textPrimary,
                  ),
                ),
              ),
            ),

            const SizedBox(height: 16),
            Divider(color: DreamscapeColors.borderSubtle, height: 1),
            const SizedBox(height: 16),

            // Analyse button
            _buildActionButton(
              label: _isAnalysing ? 'Analysing…' : 'Analyse',
              color: DreamscapeColors.amethystSmoke,
              icon: _isAnalysing
                  ? SizedBox(
                      width: 14,
                      height: 14,
                      child: CircularProgressIndicator(
                        strokeWidth: 2,
                        color: DreamscapeColors.amethystSmoke,
                      ),
                    )
                  : Icon(
                      Icons.psychology_rounded,
                      size: 16,
                      color: DreamscapeColors.amethystSmoke,
                    ),
              onTap: _isAnalysing ? null : _analyseSelectedNode,
            ),
            const SizedBox(height: 10),
            _buildActionButton(
              label: 'Open dream',
              color: DreamscapeColors.lilac,
              icon: Icon(
                Icons.open_in_new,
                size: 16,
                color: DreamscapeColors.lilac,
              ),
              onTap: () => Navigator.of(context).pushNamed(
                '/dream/${node.dreamId}',
                arguments: DreamDetailPageArgs(
                  initialText: node.snippet,
                  initialNsfw: node.isNsfw,
                ),
              ),
            ),
            const SizedBox(height: 10),
            _buildActionButton(
              label: 'Share',
              color: DreamscapeColors.dustyGrape,
              icon: Icon(
                Icons.share,
                size: 16,
                color: DreamscapeColors.dustyGrape,
              ),
              onTap: () => shareDreamLink(context, node.dreamId),
            ),

            // Explore → pivot button (hidden for root node)
            if (!node.isRoot) ...[
              const SizedBox(height: 10),
              _buildActionButton(
                label: 'Explore →',
                color: DreamscapeColors.pinkOrchid,
                icon: Icon(
                  Icons.hub_outlined,
                  size: 16,
                  color: DreamscapeColors.pinkOrchid,
                ),
                onTap: _isPivoting ? null : () => _pivotToNode(node),
              ),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildActionButton({
    required String label,
    required Color color,
    Widget? icon,
    VoidCallback? onTap,
  }) {
    return HoverTapSurface(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Opacity(
        opacity: onTap != null ? 1.0 : 0.5,
        child: Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(vertical: 11, horizontal: 16),
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.12),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: color.withValues(alpha: 0.35)),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              if (icon != null) ...[icon, const SizedBox(width: 8)],
              Text(
                label,
                style: GoogleFonts.inter(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: color,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// ── Pulsing glow loading indicator ───────────────────────────────────────────
class _PulsingGlowCircle extends StatefulWidget {
  @override
  State<_PulsingGlowCircle> createState() => _PulsingGlowCircleState();
}

class _PulsingGlowCircleState extends State<_PulsingGlowCircle>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;
  late final Animation<double> _anim;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat(reverse: true);
    _anim = Tween<double>(
      begin: 0.35,
      end: 1.0,
    ).animate(CurvedAnimation(parent: _ctrl, curve: Curves.easeInOut));
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _anim,
      builder: (_, child) => Opacity(opacity: _anim.value, child: child),
      child: Container(
        width: 80,
        height: 80,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          color: DreamscapeColors.pinkOrchid.withValues(alpha: 0.25),
          boxShadow: [
            BoxShadow(
              color: DreamscapeColors.glowPink,
              blurRadius: 32,
              spreadRadius: 12,
            ),
          ],
        ),
        child: const Icon(
          Icons.hub_outlined,
          color: DreamscapeColors.pinkOrchid,
          size: 36,
        ),
      ),
    );
  }
}

// ── CustomPainter ─────────────────────────────────────────────────────────────
class _GraphPainter extends CustomPainter {
  final List<GraphNode> nodes;
  final GraphNode? selectedNode;

  _GraphPainter({required this.nodes, required this.selectedNode});

  @override
  void paint(Canvas canvas, Size size) {
    if (nodes.isEmpty) return;
    final root = nodes.first;

    // Pass 1: Edges
    for (int i = 1; i < nodes.length; i++) {
      final node = nodes[i];
      final edgeOpacity = (node.similarity * node.opacity).clamp(0.0, 1.0);
      if (edgeOpacity < 0.01) continue;

      final gradient = LinearGradient(
        colors: [
          DreamscapeColors.pinkOrchid.withValues(alpha: edgeOpacity * 0.85),
          DreamscapeColors.dustyGrape.withValues(alpha: edgeOpacity * 0.35),
        ],
      );

      canvas.drawLine(
        root.position,
        node.position,
        Paint()
          ..shader = gradient.createShader(
            Rect.fromPoints(root.position, node.position),
          )
          ..strokeWidth = 1.5 + node.similarity * 1.5
          ..style = PaintingStyle.stroke
          ..strokeCap = StrokeCap.round,
      );
    }

    // Pass 2: Related nodes
    for (int i = 1; i < nodes.length; i++) {
      _drawRelatedNode(canvas, nodes[i]);
    }

    // Pass 3: Root (on top)
    _drawRootNode(canvas, root);
  }

  void _drawRelatedNode(Canvas canvas, GraphNode node) {
    final r = node.radius;
    final pos = node.position;
    final opacity = node.opacity;
    final isSelected = node.dreamId == selectedNode?.dreamId;

    // Glow
    canvas.drawCircle(
      pos,
      r + 8,
      Paint()
        ..color = DreamscapeColors.amethystSmoke.withValues(
          alpha: node.similarity * opacity * 0.22,
        )
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 12),
    );

    // Fill
    canvas.drawCircle(
      pos,
      r,
      Paint()
        ..color = DreamscapeColors.dustyGrape.withValues(
          alpha: (0.45 + node.similarity * 0.45) * opacity,
        ),
    );

    // Selection ring
    if (isSelected) {
      canvas.drawCircle(
        pos,
        r + 3,
        Paint()
          ..color = DreamscapeColors.pinkOrchid.withValues(
            alpha: opacity * 0.85,
          )
          ..style = PaintingStyle.stroke
          ..strokeWidth = 2.0,
      );
    }

    // Border
    canvas.drawCircle(
      pos,
      r,
      Paint()
        ..color = DreamscapeColors.lilac.withValues(alpha: 0.5 * opacity)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.0,
    );

    _drawLabel(canvas, node.shortId, pos, r, opacity);
  }

  void _drawRootNode(Canvas canvas, GraphNode root) {
    final r = root.radius;
    final pos = root.position;
    final opacity = root.opacity;

    // Outer glow
    canvas.drawCircle(
      pos,
      r + 18,
      Paint()
        ..color = DreamscapeColors.pinkOrchid.withValues(alpha: opacity * 0.3)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 22),
    );

    // Fill
    canvas.drawCircle(
      pos,
      r,
      Paint()
        ..color = DreamscapeColors.pinkOrchid.withValues(alpha: opacity * 0.95),
    );

    // Inner highlight
    canvas.drawCircle(
      pos,
      r * 0.52,
      Paint()
        ..color = Colors.white.withValues(alpha: opacity * 0.22)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 8),
    );

    // Border
    canvas.drawCircle(
      pos,
      r,
      Paint()
        ..color = Colors.white.withValues(alpha: opacity * 0.55)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 1.5,
    );

    _drawLabel(canvas, root.shortId, pos, r, opacity, isRoot: true);
  }

  void _drawLabel(
    Canvas canvas,
    String text,
    Offset center,
    double radius,
    double opacity, {
    bool isRoot = false,
  }) {
    final painter = TextPainter(
      text: TextSpan(
        text: text,
        style: TextStyle(
          fontSize: isRoot ? 13 : 11,
          fontWeight: isRoot ? FontWeight.w700 : FontWeight.w500,
          color: (isRoot ? Colors.white : DreamscapeColors.textPrimary)
              .withValues(alpha: opacity),
        ),
      ),
      textDirection: TextDirection.ltr,
    )..layout();

    painter.paint(
      canvas,
      Offset(center.dx - painter.width / 2, center.dy + radius + 6),
    );
  }

  @override
  // Always repaint: nodes are mutated in-place each physics tick,
  // so reference equality would give false negatives.
  bool shouldRepaint(_GraphPainter old) => true;
}
