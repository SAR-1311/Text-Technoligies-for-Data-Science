import 'package:Dreamscape/theme/text.dart';
import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:google_fonts/google_fonts.dart';

import '../services/dream_service.dart';
import '../theme/colors.dart';
import '../utils/dream_links.dart';
import '../widgets/hover_tap_surface.dart';
import '../widgets/liquid_glass_container.dart';
import '../widgets/nsfw_badge.dart';
import 'dream_graph_page.dart';

class DreamDetailPageArgs {
  final String? initialText;
  final String? initialTitle;
  final bool? initialNsfw;

  const DreamDetailPageArgs({
    this.initialText,
    this.initialTitle,
    this.initialNsfw,
  });
}

class DreamDetailPage extends StatefulWidget {
  final String dreamId;
  final String? initialText;
  final String? initialTitle;
  final bool? initialNsfw;

  const DreamDetailPage({
    super.key,
    required this.dreamId,
    this.initialText,
    this.initialTitle,
    this.initialNsfw,
  });

  @override
  State<DreamDetailPage> createState() => _DreamDetailPageState();
}

class _DreamDetailPageState extends State<DreamDetailPage> {
  String? _text;
  String _title = '';
  bool _isNsfw = false;
  bool _isLoading = true;
  bool _isLoadingFullText = false;
  bool _isAnalysing = false;
  String? _error;

  @override
  void initState() {
    super.initState();

    _text = widget.initialText;
    _title = widget.initialTitle ?? '';
    _isNsfw = widget.initialNsfw ?? false;
    _isLoadingFullText = _text != null && _text!.isNotEmpty;

    _loadDream();
  }

  Future<void> _loadDream() async {
    setState(() {
      _isLoading = _text == null;
      _isLoadingFullText = _text != null && _text!.isNotEmpty;
      _error = null;
    });

    try {
      final response = await DreamService.getDream(widget.dreamId);
      if (!mounted) return;

      if (response['error'] != null) {
        setState(() {
          _error = response['error'].toString();
          _isLoading = false;
        });
        return;
      }

      setState(() {
        _title = (response['title'] ?? '').toString();
        _text = (response['text'] ?? response['content'] ?? _text ?? '')
            .toString();
        _isNsfw = response['nsfw'] == true;
        _isLoading = false;
        _isLoadingFullText = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _isLoading = false;
        _isLoadingFullText = false;
      });
    }
  }

  Future<void> _analyseDream() async {
    setState(() {
      _isAnalysing = true;
    });

    try {
      final response = await DreamService.analyseDream(widget.dreamId);
      if (!mounted) return;

      if (response['error'] != null) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Error: ${response['error']}')));
        return;
      }

      _showAnalysisDialog(response);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Analysis failed: $e')));
    } finally {
      if (mounted) {
        setState(() {
          _isAnalysing = false;
        });
      }
    }
  }

  void _showAnalysisDialog(Map<String, dynamic> response) {
    showDialog(
      context: context,
      builder: (context) => Dialog(
        backgroundColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
        child: LiquidGlassContainer(
          backgroundColor: DreamscapeColors.surfaceDark,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: DreamscapeColors.borderSubtle),
          child: Container(
            constraints: const BoxConstraints(maxWidth: 700, maxHeight: 600),
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      Icons.psychology,
                      color: DreamscapeColors.amethystSmoke,
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Dream Analysis',
                        style: GoogleFonts.playfairDisplay(
                          fontSize: 24,
                          fontWeight: FontWeight.w700,
                          color: DreamscapeColors.pinkOrchid,
                        ),
                      ),
                    ),
                    IconButton(
                      icon: Icon(
                        Icons.close,
                        color: DreamscapeColors.textPrimary,
                      ),
                      onPressed: () => Navigator.of(context).pop(),
                    ),
                  ],
                ),
                Divider(color: DreamscapeColors.borderSubtle),
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: DreamscapeColors.lilac.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(
                      color: DreamscapeColors.lilac.withValues(alpha: 0.3),
                    ),
                  ),
                  child: Row(
                    children: [
                      Icon(
                        Icons.info_outline,
                        size: 16,
                        color: DreamscapeColors.dustyGrape,
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          response['disclaimer'] ??
                              'For entertainment purposes only.',
                          style: TextStyle(
                            fontSize: 12,
                            color: DreamscapeColors.textSecondary,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 16),
                Flexible(
                  child: SingleChildScrollView(
                    child: MarkdownBody(
                      data: response['analysis'] ?? 'No analysis available.',
                      styleSheet: MarkdownStyleSheet(
                        p: TextStyle(
                          fontSize: 14,
                          height: 1.6,
                          color: DreamscapeColors.textPrimary,
                        ),
                        h1: TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.bold,
                          color: DreamscapeColors.pinkOrchid,
                        ),
                        h2: TextStyle(
                          fontSize: 18,
                          fontWeight: FontWeight.bold,
                          color: DreamscapeColors.lilac,
                        ),
                        h3: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                          color: DreamscapeColors.amethystSmoke,
                        ),
                        strong: TextStyle(
                          fontWeight: FontWeight.bold,
                          color: DreamscapeColors.textPrimary,
                        ),
                        em: TextStyle(
                          fontStyle: FontStyle.italic,
                          color: DreamscapeColors.textPrimary,
                        ),
                        listBullet: TextStyle(
                          color: DreamscapeColors.amethystSmoke,
                        ),
                        code: TextStyle(
                          backgroundColor: DreamscapeColors.lilac.withValues(
                            alpha: 0.1,
                          ),
                          color: DreamscapeColors.textPrimary,
                          fontFamily: 'monospace',
                        ),
                      ),
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: DreamscapeColors.background,
      body: Container(
        decoration: BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              DreamscapeColors.background,
              DreamscapeColors.surfaceDark,
              DreamscapeColors.surfaceMedium.withValues(alpha: 0.3),
            ],
          ),
        ),
        child: SafeArea(
          child: Column(
            children: [
              _buildHeader(),
              Expanded(child: _buildBody()),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildHeader() {
    return LiquidGlassContainer(
      blur: 20.0,
      backgroundColor: DreamscapeColors.glassDark,
      borderRadius: BorderRadius.zero,
      border: null,
      padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
      boxShadow: [
        BoxShadow(
          color: DreamscapeColors.shadowDark,
          blurRadius: 16,
          offset: const Offset(0, 4),
        ),
      ],
      child: Row(
        children: [
          HoverTapSurface(
            onTap: () => Navigator.of(context).maybePop(),
            borderRadius: BorderRadius.circular(12),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 6),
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
                      color: DreamscapeColors.textSecondary,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              'Dream ${widget.dreamId.length > 8 ? widget.dreamId.substring(0, 8) : widget.dreamId}',
              style: GoogleFonts.playfairDisplay(
                fontSize: 24,
                fontWeight: FontWeight.w700,
                color: DreamscapeColors.pinkOrchid,
              ),
            ),
          ),
          if (_isNsfw) const NsfwBadge(size: 30),
        ],
      ),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return Center(
        child: CircularProgressIndicator(
          valueColor: AlwaysStoppedAnimation<Color>(
            DreamscapeColors.pinkOrchid,
          ),
        ),
      );
    }

    final hasAnyText = (_text ?? '').trim().isNotEmpty;
    if (_error != null && !hasAnyText) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: LiquidGlassContainer(
            backgroundColor: DreamscapeColors.glassMedium,
            borderRadius: BorderRadius.circular(20),
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  _error!,
                  style: GoogleFonts.inter(
                    color: DreamscapeColors.textSecondary,
                  ),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: 12),
                FilledButton(onPressed: _loadDream, child: const Text('Retry')),
              ],
            ),
          ),
        ),
      );
    }

    final text = _text ?? '';

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        LiquidGlassContainer(
          backgroundColor: DreamscapeColors.glassMedium,
          borderRadius: BorderRadius.circular(20),
          border: Border.all(color: DreamscapeColors.borderSubtle),
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (_title.trim().isNotEmpty) ...[
                Text(
                  _title,
                  style: GoogleFonts.playfairDisplay(
                    fontSize: 26,
                    color: DreamscapeColors.textPrimary,
                    fontWeight: FontWeight.w600,
                  ),
                ),
                const SizedBox(height: 12),
              ],
              Text(
                'Dream ID: ${widget.dreamId}',
                style: GoogleFonts.inter(
                  fontSize: 12,
                  color: DreamscapeColors.textSecondary,
                ),
              ),
              const SizedBox(height: 16),
              if (_isLoadingFullText) ...[
                Row(
                  children: [
                    const SizedBox(
                      width: 16,
                      height: 16,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    ),
                    const SizedBox(width: 8),
                    Text(
                      'Loading full dream text...',
                      style: GoogleFonts.inter(
                        fontSize: 13,
                        color: DreamscapeColors.textSecondary,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
              ],
              if (_error != null && hasAnyText) ...[
                Text(
                  'Could not refresh full text: $_error',
                  style: GoogleFonts.inter(
                    fontSize: 12,
                    color: Colors.red.shade300,
                  ),
                ),
                const SizedBox(height: 10),
              ],
              SelectableText(
                text,
                style: GoogleFonts.inter(
                  fontSize: 16,
                  height: 1.65,
                  color: DreamscapeColors.textPrimary,
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        Wrap(
          spacing: 10,
          runSpacing: 10,
          children: [
            _buildActionPill(
              label: 'Share',
              icon: Icons.share,
              color: DreamscapeColors.lilac,
              onTap: () => shareDreamLink(context, widget.dreamId),
            ),
            _buildActionPill(
              label: _isAnalysing ? 'Analysing...' : 'Analyse',
              icon: Icons.psychology,
              color: DreamscapeColors.amethystSmoke,
              onTap: _isAnalysing ? null : _analyseDream,
            ),
            _buildActionPill(
              label: DreamScapeName.similarDreams,
              icon: Icons.hub_outlined,
              color: DreamscapeColors.pinkOrchid,
              onTap: () {
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => DreamGraphPage(
                      dreamId: widget.dreamId,
                      initialSnippet: text,
                    ),
                  ),
                );
              },
            ),
          ],
        ),
      ],
    );
  }

  Widget _buildActionPill({
    required String label,
    required IconData icon,
    required Color color,
    required VoidCallback? onTap,
  }) {
    return HoverTapSurface(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Opacity(
        opacity: onTap != null ? 1.0 : 0.5,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.15),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: color.withValues(alpha: 0.4)),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(icon, size: 16, color: color),
              const SizedBox(width: 7),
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
