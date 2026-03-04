import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import '../services/dream_service.dart';
import '../models/search_result.dart';
import '../theme/colors.dart';
import '../widgets/liquid_glass_container.dart';
import 'dream_graph_page.dart';

class DreamscapeSearch extends StatefulWidget {
  const DreamscapeSearch({super.key});

  @override
  State<DreamscapeSearch> createState() => _DreamscapeSearchState();
}

class _DreamscapeSearchState extends State<DreamscapeSearch> {
  final TextEditingController _searchController = TextEditingController();
  final FocusNode _focusNode = FocusNode();
  bool _isSearching = false;
  bool _hasSearched = false;
  List<SearchResult> _results = [];
  String? _error;
  String _lastQuery = '';
  String? _analysingDreamId;
  int _dreamCount = 0;
  bool _loadingCount = true;

  String _shortId(String id) {
    if (id.isEmpty) return 'unknown';
    return id.length <= 8 ? id : id.substring(0, 8);
  }

  double _relativeScore(SearchResult result) {
    if (_results.isEmpty) return 0;
    final topScore = _results.first.score;
    if (topScore <= 0) return 0;
    final value = (result.score / topScore) * 100;
    return value.clamp(0, 100).toDouble();
  }

  @override
  void initState() {
    super.initState();
    _loadDreamCount();
  }

  @override
  void dispose() {
    _searchController.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  Future<void> _loadDreamCount() async {
    try {
      final response = await DreamService.getDreamCount();
      if (mounted && response['error'] == null) {
        setState(() {
          _dreamCount = response['count'] ?? 0;
          _loadingCount = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _loadingCount = false;
        });
      }
    }
  }

  Future<void> _performRandomSearch() async {
    setState(() {
      _isSearching = true;
      _error = null;
      _lastQuery = '';
    });

    try {
      final response = await DreamService.getRandomDream();

      if (response['error'] != null) {
        setState(() {
          _error = response['error'];
          _results = [];
          _hasSearched = true;
        });
        return;
      }

      // Convert random dream to search result format
      final randomDream = SearchResult(
        dreamId: response['dream_id'],
        snippet: response['snippet'] ?? response['text'] ?? '',
        score: 1.0,
      );

      setState(() {
        _results = [randomDream];
        _hasSearched = true;
        _lastQuery = "I'm Feeling Dreamy";
      });
    } catch (e) {
      setState(() {
        _error = e.toString();
        _results = [];
        _hasSearched = true;
      });
    } finally {
      setState(() {
        _isSearching = false;
      });
    }
  }

  Future<void> _performSearch() async {
    final query = _searchController.text.trim();
    if (query.isEmpty) return;

    setState(() {
      _isSearching = true;
      _error = null;
      _lastQuery = query;
    });

    try {
      final results = await DreamService.search(query);
      setState(() {
        _results = results;
        _hasSearched = true;
      });
    } catch (e) {
      setState(() {
        _error = e.toString();
        _results = [];
        _hasSearched = true;
      });
    } finally {
      setState(() {
        _isSearching = false;
      });
    }
  }

  void _clearSearch() {
    setState(() {
      _searchController.clear();
      _hasSearched = false;
      _results = [];
      _error = null;
      _lastQuery = '';
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: DreamscapeColors.background,
      body: _hasSearched ? _buildResultsView() : _buildHomeView(),
    );
  }

  Widget _buildHomeView() {
    return Container(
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
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              _buildLogo(size: 82),
              const SizedBox(height: 20),
              if (!_loadingCount)
                Text(
                  '$_dreamCount dreams searchable',
                  style: GoogleFonts.inter(
                    fontSize: 15,
                    color: DreamscapeColors.textSecondary,
                    fontWeight: FontWeight.w400,
                    letterSpacing: 0.5,
                  ),
                ),
              const SizedBox(height: 56),
              _buildSearchBar(expanded: false),
              const SizedBox(height: 40),
              _buildSearchButtons(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildResultsView() {
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [DreamscapeColors.background, DreamscapeColors.surfaceDark],
        ),
      ),
      child: Column(
        children: [
          _buildResultsHeader(),
          Divider(
            height: 1,
            thickness: 1,
            color: DreamscapeColors.borderSubtle,
          ),
          Expanded(child: _buildResultsList()),
        ],
      ),
    );
  }

  Widget _buildResultsHeader() {
    return LiquidGlassContainer(
      blur: 20.0,
      backgroundColor: DreamscapeColors.glassDark,
      borderRadius: BorderRadius.zero,
      border: null,
      padding: const EdgeInsets.symmetric(horizontal: 32, vertical: 20),
      boxShadow: [
        BoxShadow(
          color: DreamscapeColors.shadowDark,
          blurRadius: 16,
          offset: const Offset(0, 4),
        ),
      ],
      child: Row(
        children: [
          GestureDetector(
            onTap: _clearSearch,
            child: MouseRegion(
              cursor: SystemMouseCursors.click,
              child: _buildLogo(size: 36),
            ),
          ),
          const SizedBox(width: 40),
          Expanded(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 720),
              child: _buildSearchBar(expanded: true),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildLogo({required double size}) {
    return Text(
      'Dreamscape',
      style: GoogleFonts.playfairDisplay(
        fontSize: size,
        fontWeight: FontWeight.w700,
        color: DreamscapeColors.pinkOrchid,
        letterSpacing: -0.5,
        height: 1.2,
      ),
    );
  }

  Widget _buildSearchBar({required bool expanded}) {
    final width = expanded ? double.infinity : 620.0;

    return LiquidGlassContainer(
      width: width,
      blur: 16.0,
      backgroundColor: DreamscapeColors.glassMedium,
      borderRadius: BorderRadius.circular(28),
      border: Border.all(color: DreamscapeColors.borderAccent, width: 1.5),
      padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 4),
      boxShadow: [
        BoxShadow(
          color: DreamscapeColors.shadowDark,
          blurRadius: 32,
          spreadRadius: -4,
          offset: const Offset(0, 12),
        ),
        BoxShadow(
          color: DreamscapeColors.glowPink,
          blurRadius: 40,
          spreadRadius: -8,
          offset: const Offset(0, 8),
        ),
      ],
      child: Row(
        children: [
          Padding(
            padding: const EdgeInsets.only(left: 20),
            child: Icon(
              Icons.search_rounded,
              color: DreamscapeColors.pinkOrchid,
              size: 22,
            ),
          ),
          Expanded(
            child: TextField(
              controller: _searchController,
              focusNode: _focusNode,
              decoration: InputDecoration(
                hintText: 'Search your dreams...',
                hintStyle: GoogleFonts.inter(
                  color: DreamscapeColors.textTertiary,
                  fontSize: 16,
                  fontWeight: FontWeight.w400,
                ),
                border: InputBorder.none,
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 16,
                ),
              ),
              style: GoogleFonts.inter(
                fontSize: 16,
                color: DreamscapeColors.textPrimary,
                fontWeight: FontWeight.w400,
              ),
              onSubmitted: (_) => _performSearch(),
            ),
          ),
          if (_searchController.text.isNotEmpty)
            IconButton(
              icon: Icon(
                Icons.close_rounded,
                color: DreamscapeColors.textSecondary,
                size: 20,
              ),
              onPressed: () {
                _searchController.clear();
                _focusNode.requestFocus();
                setState(() {});
              },
            ),
          const SizedBox(width: 8),
          Container(
            decoration: BoxDecoration(
              color: DreamscapeColors.pinkOrchid.withValues(alpha: 0.15),
              borderRadius: BorderRadius.circular(24),
            ),
            child: IconButton(
              icon: Icon(
                Icons.nights_stay_rounded,
                color: DreamscapeColors.pinkOrchid,
                size: 20,
              ),
              onPressed: _performSearch,
              tooltip: 'Search dreams',
            ),
          ),
          const SizedBox(width: 4),
        ],
      ),
    );
  }

  Widget _buildSearchButtons() {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        _buildButton('Dreamscape Search', _performSearch, isPrimary: true),
        const SizedBox(width: 16),
        _buildButton(
          "I'm Feeling Dreamy",
          _performRandomSearch,
          isPrimary: false,
        ),
      ],
    );
  }

  Widget _buildButton(
    String text,
    VoidCallback onPressed, {
    required bool isPrimary,
  }) {
    return LiquidGlassContainer(
      blur: 12.0,
      backgroundColor: isPrimary
          ? DreamscapeColors.pinkOrchid.withValues(alpha: 0.2)
          : DreamscapeColors.dustyGrape.withValues(alpha: 0.2),
      borderRadius: BorderRadius.circular(20),
      border: Border.all(
        color: isPrimary
            ? DreamscapeColors.pinkOrchid.withValues(alpha: 0.5)
            : DreamscapeColors.lilac.withValues(alpha: 0.3),
        width: 1.5,
      ),
      padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 14),
      boxShadow: [
        BoxShadow(
          color: isPrimary
              ? DreamscapeColors.glowPink
              : DreamscapeColors.shadowDark,
          blurRadius: 20,
          offset: const Offset(0, 6),
        ),
      ],
      child: Text(
        text,
        style: GoogleFonts.inter(
          fontSize: 15,
          fontWeight: FontWeight.w600,
          color: isPrimary
              ? DreamscapeColors.pinkOrchid
              : DreamscapeColors.lilac,
          letterSpacing: 0.3,
        ),
      ),
    );
  }

  Widget _buildResultsList() {
    if (_isSearching) {
      return Center(
        child: CircularProgressIndicator(
          valueColor: AlwaysStoppedAnimation<Color>(
            DreamscapeColors.dustyGrape,
          ),
        ),
      );
    }

    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(
                Icons.error_outline,
                size: 64,
                color: DreamscapeColors.amethystSmoke,
              ),
              const SizedBox(height: 16),
              Text(
                'Something went wrong',
                style: TextStyle(
                  fontSize: 18,
                  color: DreamscapeColors.textPrimary,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                _error!,
                style: TextStyle(
                  fontSize: 14,
                  color: DreamscapeColors.textSecondary,
                ),
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      );
    }

    if (_results.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(
                Icons.cloud_off,
                size: 64,
                color: DreamscapeColors.amethystSmoke,
              ),
              const SizedBox(height: 16),
              Text(
                'No dreams found for "$_lastQuery"',
                style: TextStyle(
                  fontSize: 18,
                  color: DreamscapeColors.textPrimary,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'Try different keywords',
                style: TextStyle(
                  fontSize: 14,
                  color: DreamscapeColors.textSecondary,
                ),
              ),
            ],
          ),
        ),
      );
    }

    return ListView.builder(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
      itemCount: _results.length + 1,
      itemBuilder: (context, index) {
        if (index == 0) {
          return Padding(
            padding: const EdgeInsets.only(bottom: 16, left: 8),
            child: Text(
              'About ${_results.length} result${_results.length == 1 ? '' : 's'}',
              style: TextStyle(
                fontSize: 14,
                color: DreamscapeColors.textSecondary,
              ),
            ),
          );
        }

        final result = _results[index - 1];
        return Container(
          margin: EdgeInsets.only(bottom: 30.0),
          child: _buildResultItem(result),
        );
      },
    );
  }

  Widget _buildResultItem(SearchResult result) {
    return LiquidGlassContainer(
      blur: 16.0,
      backgroundColor: DreamscapeColors.glassMedium,
      borderRadius: BorderRadius.circular(24),
      border: Border.all(color: DreamscapeColors.borderSubtle, width: 1),
      padding: const EdgeInsets.all(24),
      boxShadow: [
        BoxShadow(
          color: DreamscapeColors.shadowDark,
          blurRadius: 24,
          offset: const Offset(0, 8),
        ),
        BoxShadow(
          color: DreamscapeColors.glowPink,
          blurRadius: 32,
          spreadRadius: -8,
          offset: const Offset(0, 4),
        ),
      ],
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: DreamscapeColors.pinkOrchid.withValues(alpha: 0.15),
                  borderRadius: BorderRadius.circular(16),
                  border: Border.all(
                    color: DreamscapeColors.pinkOrchid.withValues(alpha: 0.3),
                    width: 1,
                  ),
                ),
                child: Icon(
                  Icons.nights_stay_rounded,
                  size: 18,
                  color: DreamscapeColors.pinkOrchid,
                ),
              ),
              const SizedBox(width: 16),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'dreamscape.app',
                      style: GoogleFonts.inter(
                        fontSize: 13,
                        color: DreamscapeColors.textSecondary,
                        fontWeight: FontWeight.w500,
                      ),
                    ),
                    const SizedBox(height: 2),
                    Text(
                      'dream/${_shortId(result.dreamId)}',
                      style: GoogleFonts.inter(
                        fontSize: 12,
                        color: DreamscapeColors.textTertiary,
                        fontWeight: FontWeight.w400,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          GestureDetector(
            onTap: () => _showDreamDetail(result),
            child: MouseRegion(
              cursor: SystemMouseCursors.click,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Dream ${_shortId(result.dreamId)}',
                    style: GoogleFonts.inter(
                      fontSize: 20,
                      fontWeight: FontWeight.w600,
                      color: DreamscapeColors.pinkOrchid,
                      height: 1.3,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    result.snippet,
                    style: GoogleFonts.inter(
                      fontSize: 15,
                      color: DreamscapeColors.textPrimary,
                      height: 1.6,
                      fontWeight: FontWeight.w400,
                    ),
                    maxLines: 3,
                    overflow: TextOverflow.ellipsis,
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 16),
          Row(
            children: [
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: DreamscapeColors.lilac.withValues(alpha: 0.15),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: DreamscapeColors.lilac.withValues(alpha: 0.3),
                    width: 1,
                  ),
                ),
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Icon(
                      Icons.star_rounded,
                      size: 14,
                      color: DreamscapeColors.lilac,
                    ),
                    const SizedBox(width: 6),
                    Text(
                      '${_relativeScore(result).toStringAsFixed(0)}%',
                      style: GoogleFonts.inter(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: DreamscapeColors.lilac,
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(width: 12),
              _buildGraphButton(result),
              const SizedBox(width: 8),
              _buildAnalyseButton(result),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildGraphButton(SearchResult result) {
    return MouseRegion(
      cursor: SystemMouseCursors.click,
      child: GestureDetector(
        onTap: () => Navigator.push(
          context,
          MaterialPageRoute(
            builder: (_) => DreamGraphPage(
              dreamId: result.dreamId,
              initialSnippet: result.snippet,
              searchQuery: _lastQuery,
            ),
          ),
        ),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
          decoration: BoxDecoration(
            color: DreamscapeColors.dustyGrape.withValues(alpha: 0.15),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(
              color: DreamscapeColors.dustyGrape.withValues(alpha: 0.4),
            ),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(
                Icons.hub_outlined,
                size: 15,
                color: DreamscapeColors.amethystSmoke,
              ),
              const SizedBox(width: 7),
              Text(
                'Explore',
                style: GoogleFonts.inter(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: DreamscapeColors.amethystSmoke,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildAnalyseButton(SearchResult result) {
    final isAnalysing = _analysingDreamId == result.dreamId;

    return MouseRegion(
      cursor: isAnalysing ? SystemMouseCursors.wait : SystemMouseCursors.click,
      child: GestureDetector(
        onTap: isAnalysing ? null : () => _analyseAndShowResults(result),
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          decoration: BoxDecoration(
            color: DreamscapeColors.amethystSmoke.withValues(alpha: 0.15),
            borderRadius: BorderRadius.circular(14),
            border: Border.all(
              color: DreamscapeColors.amethystSmoke.withValues(alpha: 0.4),
              width: 1,
            ),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (isAnalysing)
                SizedBox(
                  width: 14,
                  height: 14,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    valueColor: AlwaysStoppedAnimation<Color>(
                      DreamscapeColors.amethystSmoke,
                    ),
                  ),
                )
              else
                Icon(
                  Icons.psychology_rounded,
                  size: 16,
                  color: DreamscapeColors.amethystSmoke,
                ),
              const SizedBox(width: 8),
              Text(
                isAnalysing ? 'Analysing...' : 'Analyse',
                style: GoogleFonts.inter(
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: DreamscapeColors.amethystSmoke,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Future<void> _analyseAndShowResults(SearchResult result) async {
    setState(() {
      _analysingDreamId = result.dreamId;
    });

    try {
      final response = await DreamService.analyseDream(result.dreamId);

      if (!mounted) return;

      if (response['error'] != null) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text('Error: ${response['error']}')));
        return;
      }

      _showAnalysisDialog(result, response);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Analysis failed: $e')));
    } finally {
      if (mounted) {
        setState(() {
          _analysingDreamId = null;
        });
      }
    }
  }

  void _showAnalysisDialog(SearchResult result, Map<String, dynamic> response) {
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

  void _showDreamDetail(SearchResult result) {
    showDialog(
      context: context,
      builder: (context) => _DreamDetailDialog(result: result),
    );
  }
}

class _DreamDetailDialog extends StatefulWidget {
  final SearchResult result;

  const _DreamDetailDialog({required this.result});

  @override
  State<_DreamDetailDialog> createState() => _DreamDetailDialogState();
}

class _DreamDetailDialogState extends State<_DreamDetailDialog> {
  String? _fullText;
  bool _isLoading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _fetchFullDream();
  }

  Future<void> _fetchFullDream() async {
    try {
      final response = await DreamService.getDream(widget.result.dreamId);
      if (!mounted) return;

      if (response['error'] != null) {
        setState(() {
          _error = response['error'];
          _isLoading = false;
        });
      } else {
        setState(() {
          _fullText = response['text'] ?? widget.result.snippet;
          _isLoading = false;
        });
      }
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e.toString();
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Dialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
      child: Container(
        constraints: const BoxConstraints(maxWidth: 600, maxHeight: 500),
        padding: const EdgeInsets.all(24),
        decoration: BoxDecoration(
          color: DreamscapeColors.dustyGrape,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.nights_stay, color: DreamscapeColors.textPrimary),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    'Dream Details',
                    style: GoogleFonts.poppins(
                      fontSize: 20,
                      fontWeight: FontWeight.w600,
                      color: DreamscapeColors.textPrimary,
                    ),
                  ),
                ),
                IconButton(
                  icon: const Icon(
                    Icons.close,
                    color: DreamscapeColors.textPrimary,
                  ),
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ],
            ),
            const Divider(),
            const SizedBox(height: 16),
            Text(
              'Dream ID: ${widget.result.dreamId}',
              style: TextStyle(
                fontSize: 12,
                color: DreamscapeColors.textSecondary,
              ),
            ),
            const SizedBox(height: 8),
            Text(
              'Relevance Score: ${(widget.result.score * 100).toStringAsFixed(2)}%',
              style: TextStyle(
                fontSize: 12,
                color: DreamscapeColors.textSecondary,
              ),
            ),
            const SizedBox(height: 16),
            Flexible(
              child: _isLoading
                  ? Center(
                      child: CircularProgressIndicator(
                        valueColor: AlwaysStoppedAnimation<Color>(
                          DreamscapeColors.dustyGrape,
                        ),
                      ),
                    )
                  : _error != null
                  ? Center(
                      child: Text(
                        'Error: $_error',
                        style: TextStyle(color: DreamscapeColors.amethystSmoke),
                      ),
                    )
                  : SingleChildScrollView(
                      child: SelectableText(
                        _fullText ?? widget.result.snippet,
                        style: TextStyle(
                          fontSize: 16,
                          height: 1.6,
                          color: DreamscapeColors.textPrimary,
                        ),
                      ),
                    ),
            ),
          ],
        ),
      ),
    );
  }
}
