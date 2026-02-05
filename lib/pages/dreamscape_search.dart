import 'package:flutter/cupertino.dart';
import 'package:flutter/material.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import '../services/dream_service.dart';
import '../models/search_result.dart';
import '../theme/colors.dart';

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
      backgroundColor: _hasSearched ? DreamscapeColors.cardBackground : DreamscapeColors.background,
      body: _hasSearched ? _buildResultsView() : _buildHomeView(),
    );
  }

  Widget _buildHomeView() {
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            _buildLogo(size: 72),
            const SizedBox(height: 16),
            if (!_loadingCount)
              Text(
                '${_dreamCount.toString()} dreams searchable',
                style: TextStyle(
                  fontSize: 14,
                  color: DreamscapeColors.textSecondary,
                ),
              ),
            const SizedBox(height: 40),
            _buildSearchBar(expanded: false),
            const SizedBox(height: 32),
            _buildSearchButton(),
          ],
        ),
      ),
    );
  }

  Widget _buildResultsView() {
    return Column(
      children: [
        _buildResultsHeader(),
        const Divider(height: 1),
        Expanded(
          child: _buildResultsList(),
        ),
      ],
    );
  }

  Widget _buildResultsHeader() {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
      child: Row(
        children: [
          GestureDetector(
            onTap: _clearSearch,
            child: MouseRegion(
              cursor: SystemMouseCursors.click,
              child: _buildLogo(size: 32),
            ),
          ),
          const SizedBox(width: 32),
          Expanded(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 692),
              child: _buildSearchBar(expanded: true),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildLogo({required double size}) {
    return ShaderMask(
      shaderCallback: (bounds) => DreamscapeColors.horizontalGradient.createShader(
        Rect.fromLTWH(0, 0, bounds.width, bounds.height),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            'Dreamscape',
            style: GoogleFonts.playfairDisplay(
              fontSize: size,
              fontWeight: FontWeight.w600,
              color: Colors.white,
            ),
          ),
          Container(
            margin: const EdgeInsets.only(left: 8),
            child: Icon(
              CupertinoIcons.moon_stars_fill,
              size: size,
              color: Colors.white,
            ),
          )
        ],
      ),
    );
  }

  Widget _buildSearchBar({required bool expanded}) {
    final width = expanded ? double.infinity : 584.0;

    return Container(
      width: width,
      constraints: BoxConstraints(maxWidth: expanded ? 692 : 584),
      decoration: BoxDecoration(
        color: DreamscapeColors.cardBackground,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: DreamscapeColors.amethystSmoke.withValues(alpha: 0.3)),
        boxShadow: [
          BoxShadow(
            color: DreamscapeColors.dustyGrape.withValues(alpha: 0.1),
            blurRadius: 8,
            offset: const Offset(0, 2),
          ),
        ],
      ),
      child: Row(
        children: [
          Padding(
            padding: const EdgeInsets.only(left: 16),
            child: Icon(Icons.search, color: DreamscapeColors.amethystSmoke, size: 24),
          ),
          Expanded(
            child: TextField(
              controller: _searchController,
              focusNode: _focusNode,
              decoration: InputDecoration(
                hintText: 'Search your dreams...',
                hintStyle: TextStyle(color: DreamscapeColors.textSecondary, fontSize: 16),
                border: InputBorder.none,
                contentPadding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 14,
                ),
              ),
              style: const TextStyle(fontSize: 16),
              onSubmitted: (_) => _performSearch(),
            ),
          ),
          if (_searchController.text.isNotEmpty)
            IconButton(
              icon: Icon(Icons.clear, color: DreamscapeColors.textSecondary),
              onPressed: () {
                _searchController.clear();
                _focusNode.requestFocus();
                setState(() {});
              },
            ),
          Container(
            height: 28,
            width: 1,
            color: DreamscapeColors.border,
            margin: const EdgeInsets.symmetric(horizontal: 8),
          ),
          Padding(
            padding: const EdgeInsets.only(right: 8),
            child: IconButton(
              icon: Icon(Icons.nights_stay, color: DreamscapeColors.dustyGrape),
              onPressed: _performSearch,
              tooltip: 'Search dreams',
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSearchButton() {
    return Row(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        _buildButton('Dreamscape Search', _performSearch),
        const SizedBox(width: 12),
        _buildButton("I'm Feeling Dreamy", _performRandomSearch),
      ],
    );
  }

  Widget _buildButton(String text, VoidCallback onPressed) {
    return Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: [
            DreamscapeColors.dustyGrape,
            DreamscapeColors.amethystSmoke,
          ],
        ),
        borderRadius: BorderRadius.circular(4),
      ),
      child: ElevatedButton(
        onPressed: _isSearching ? null : onPressed,
        style: ElevatedButton.styleFrom(
          backgroundColor: Colors.transparent,
          foregroundColor: Colors.white,
          shadowColor: Colors.transparent,
          elevation: 0,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(4),
          ),
        ),
        child: Text(
          text,
          style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w500),
        ),
      ),
    );
  }

  Widget _buildResultsList() {
    if (_isSearching) {
      return Center(
        child: CircularProgressIndicator(
          valueColor: AlwaysStoppedAnimation<Color>(DreamscapeColors.dustyGrape),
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
              Icon(Icons.error_outline, size: 64, color: DreamscapeColors.amethystSmoke),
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
              Icon(Icons.cloud_off, size: 64, color: DreamscapeColors.amethystSmoke),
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
        return _buildResultItem(result);
      },
    );
  }

  Widget _buildResultItem(SearchResult result) {
    return Container(
      constraints: const BoxConstraints(maxWidth: 652),
      margin: const EdgeInsets.only(bottom: 24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                padding: const EdgeInsets.all(8),
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    colors: [
                      DreamscapeColors.lilac.withValues(alpha: 0.3),
                      DreamscapeColors.pinkOrchid.withValues(alpha: 0.3),
                    ],
                  ),
                  borderRadius: BorderRadius.circular(20),
                ),
                child: Icon(
                  Icons.nights_stay,
                  size: 16,
                  color: DreamscapeColors.dustyGrape,
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'dreamscape.app',
                      style: TextStyle(
                        fontSize: 14,
                        color: DreamscapeColors.textPrimary,
                      ),
                    ),
                    Text(
                      'dreamscape.app/dream/${result.dreamId.substring(0, 8)}...',
                      style: TextStyle(
                        fontSize: 12,
                        color: DreamscapeColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          GestureDetector(
            onTap: () => _showDreamDetail(result),
            child: MouseRegion(
              cursor: SystemMouseCursors.click,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Dream ${result.dreamId.substring(0, 8)}...',
                    style: TextStyle(
                      fontSize: 20,
                      color: DreamscapeColors.darkAmethyst,
                      decoration: TextDecoration.none,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    result.snippet,
                    style: TextStyle(
                      fontSize: 14,
                      color: DreamscapeColors.textPrimary,
                      height: 1.5,
                    ),
                    maxLines: 3,
                    overflow: TextOverflow.ellipsis,
                  )
                ],
              ),
            ),
          ),
          const SizedBox(height: 4),
          Row(
            children: [
              Icon(Icons.star, size: 14, color: DreamscapeColors.pinkOrchid),
              const SizedBox(width: 4),
              Text(
                'Relevance: ${(result.score * 100).toStringAsFixed(1)}%',
                style: TextStyle(
                  fontSize: 12,
                  color: DreamscapeColors.textSecondary,
                ),
              ),
              const SizedBox(width: 16),
              _buildAnalyseButton(result),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildAnalyseButton(SearchResult result) {
    final isAnalysing = _analysingDreamId == result.dreamId;

    return TextButton.icon(
      onPressed: isAnalysing ? null : () => _analyseAndShowResults(result),
      icon: isAnalysing
          ? const SizedBox(
              width: 14,
              height: 14,
              child: CircularProgressIndicator(strokeWidth: 2),
            )
          : const Icon(Icons.psychology, size: 14),
      label: Text(isAnalysing ? 'Analysing...' : 'Analyse'),
      style: TextButton.styleFrom(
        foregroundColor: DreamscapeColors.amethystSmoke,
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        textStyle: const TextStyle(fontSize: 12),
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
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Error: ${response['error']}')),
        );
        return;
      }

      _showAnalysisDialog(result, response);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Analysis failed: $e')),
      );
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
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
        child: Container(
          constraints: const BoxConstraints(maxWidth: 700, maxHeight: 600),
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Icon(Icons.psychology, color: DreamscapeColors.amethystSmoke),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Text(
                      'Dream Analysis',
                      style: GoogleFonts.poppins(
                        fontSize: 20,
                        fontWeight: FontWeight.w600,
                        color: DreamscapeColors.darkAmethyst,
                      ),
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close),
                    onPressed: () => Navigator.of(context).pop(),
                  ),
                ],
              ),
              const Divider(),
              const SizedBox(height: 8),
              Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: DreamscapeColors.lilac.withValues(alpha: 0.1),
                  borderRadius: BorderRadius.circular(8),
                  border: Border.all(color: DreamscapeColors.lilac.withValues(alpha: 0.3)),
                ),
                child: Row(
                  children: [
                    Icon(Icons.info_outline, size: 16, color: DreamscapeColors.dustyGrape),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        response['disclaimer'] ?? 'For entertainment purposes only.',
                        style: TextStyle(
                          fontSize: 12,
                          color: DreamscapeColors.darkAmethyst,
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
                      p: TextStyle(fontSize: 14, height: 1.6, color: DreamscapeColors.textPrimary),
                      h1: TextStyle(fontSize: 20, fontWeight: FontWeight.bold, color: DreamscapeColors.darkAmethyst),
                      h2: TextStyle(fontSize: 18, fontWeight: FontWeight.bold, color: DreamscapeColors.dustyGrape),
                      h3: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: DreamscapeColors.amethystSmoke),
                      strong: TextStyle(fontWeight: FontWeight.bold, color: DreamscapeColors.darkAmethyst),
                      em: TextStyle(fontStyle: FontStyle.italic, color: DreamscapeColors.textPrimary),
                      listBullet: TextStyle(color: DreamscapeColors.amethystSmoke),
                      code: TextStyle(
                        backgroundColor: DreamscapeColors.lilac.withValues(alpha: 0.1),
                        color: DreamscapeColors.darkAmethyst,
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
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(Icons.nights_stay, color: DreamscapeColors.dustyGrape),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    'Dream Details',
                    style: GoogleFonts.poppins(
                      fontSize: 20,
                      fontWeight: FontWeight.w600,
                      color: DreamscapeColors.darkAmethyst,
                    ),
                  ),
                ),
                IconButton(
                  icon: const Icon(Icons.close),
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
                  ? Center(child: CircularProgressIndicator(
                      valueColor: AlwaysStoppedAnimation<Color>(DreamscapeColors.dustyGrape),
                    ))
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
