import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:google_fonts/google_fonts.dart';

import '../models/dream_search_params.dart';
import '../models/search_result.dart';
import '../services/dream_service.dart';
import '../theme/colors.dart';
import '../utils/dream_links.dart';
import '../widgets/hover_tap_surface.dart';
import '../widgets/liquid_glass_container.dart';
import '../widgets/nsfw_badge.dart';
import 'dream_detail_page.dart';
import 'dream_graph_page.dart';

class DreamscapeSearch extends StatefulWidget {
  const DreamscapeSearch({super.key});

  @override
  State<DreamscapeSearch> createState() => _DreamscapeSearchState();
}

class _DreamscapeSearchState extends State<DreamscapeSearch> {
  static const int _sliderMaxLength = 10000;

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

  DreamSearchParams _searchParams = DreamSearchParams.defaults();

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
    } catch (_) {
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

      final randomDream = SearchResult(
        dreamId: response['dream_id'],
        snippet: response['snippet'] ?? response['text'] ?? '',
        score: 1.0,
        isNsfw: response['nsfw'] == true,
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
      if (mounted) {
        setState(() {
          _isSearching = false;
        });
      }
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
      final results = await DreamService.search(query, params: _searchParams);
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
      if (mounted) {
        setState(() {
          _isSearching = false;
        });
      }
    }
  }

  Future<void> _openSearchSettings() async {
    final updated = await showDialog<DreamSearchParams>(
      context: context,
      builder: (context) {
        String mode = _searchParams.mode;
        String nsfwFilter = _searchParams.nsfwFilter;
        double topK = _searchParams.topK.toDouble();
        double alpha = _searchParams.alpha;
        double lexK = _searchParams.lexK.toDouble();
        double vecK = _searchParams.vecK.toDouble();
        double rrf_k = _searchParams.rrf_k.toDouble();

        double lengthMin = _searchParams.lengthMinChars
            .toDouble()
            .clamp(0, _sliderMaxLength)
            .toDouble();
        double lengthMax = (_searchParams.lengthMaxChars ?? _sliderMaxLength)
            .toDouble()
            .clamp(lengthMin, _sliderMaxLength)
            .toDouble();

        return StatefulBuilder(
          builder: (context, setModalState) {
            return Dialog(
              backgroundColor: Colors.transparent,
              shape: RoundedRectangleBorder(
                borderRadius: BorderRadius.circular(20),
              ),
              child: LiquidGlassContainer(
                backgroundColor: DreamscapeColors.surfaceDark,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: DreamscapeColors.borderSubtle),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 720),
                  child: SingleChildScrollView(
                    padding: const EdgeInsets.all(24),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Icon(
                              Icons.tune_rounded,
                              color: DreamscapeColors.pinkOrchid,
                            ),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                'Search Settings',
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
                        const SizedBox(height: 16),
                        Divider(color: DreamscapeColors.borderSubtle),
                        const SizedBox(height: 16),
                        Text(
                          'Search mode',
                          style: GoogleFonts.inter(
                            color: DreamscapeColors.amethystSmoke,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 8),
                        DropdownButtonFormField<String>(
                          initialValue: mode,
                          dropdownColor: DreamscapeColors.surfaceDark,
                          decoration: const InputDecoration(
                            border: OutlineInputBorder(),
                            isDense: true,
                          ),
                          items: const [
                            DropdownMenuItem(
                              value: 'indexed',
                              child: Text(
                                'Lexical',
                                style: TextStyle(
                                  color: DreamscapeColors.textPrimary,
                                ),
                              ),
                            ),

                            DropdownMenuItem(
                              value: 'vector',
                              child: Text(
                                'Semantic Similarity (Vector)',
                                style: TextStyle(
                                  color: DreamscapeColors.textPrimary,
                                ),
                              ),
                            ),
                            DropdownMenuItem(
                              value: 'hybrid',
                              child: Text(
                                'Hybrid - Weighted (Lexical + Vector)',
                                style: TextStyle(
                                  color: DreamscapeColors.textPrimary,
                                ),
                              ),
                            ),
                            DropdownMenuItem(
                              value: 'rrf',
                              child: Text(
                                'Hybrid - RRF (Lexical + Vector)',
                                style: TextStyle(
                                  color: DreamscapeColors.textPrimary,
                                ),
                              ),
                            ),
                            DropdownMenuItem(
                              value: 'rerank',
                              child: Text(
                                'Hybrid - Rerank (Lexical -> Vector) (Default)',
                                style: TextStyle(
                                  color: DreamscapeColors.textPrimary,
                                ),
                              ),
                            ),
                          ],
                          onChanged: (value) {
                            if (value == null) return;
                            setModalState(() {
                              mode = value;
                              // Build temp params from current modal state
                              final current = DreamSearchParams(
                                mode: mode,
                                topK: topK.round(),
                                lengthMinChars: lengthMin.round(),
                                lengthMaxChars:
                                    lengthMax.round() >= _sliderMaxLength
                                    ? null
                                    : lengthMax.round(),
                                alpha: alpha,
                                lexK: lexK.round(),
                                vecK: vecK.round(),
                                nsfwFilter: nsfwFilter,
                                rrf_k: rrf_k.round(),
                              );

                              // Apply mode preset
                              final updated =
                                  DreamSearchParams.withModeDefaults(
                                    value,
                                    base: current,
                                  );

                              // Push values back into modal controls
                              alpha = updated.alpha;
                              lexK = updated.lexK.toDouble();
                              vecK = updated.vecK.toDouble();
                              rrf_k = updated.rrf_k.toDouble();

                              lengthMin = updated.lengthMinChars.toDouble();
                            });
                          },
                        ),

                        const SizedBox(height: 16),
                        Text(
                          'General Settings',
                          style: GoogleFonts.inter(
                            color: DreamscapeColors.amethystSmoke,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 16),

                        _SliderLabel(
                          label: 'Top K',
                          value: topK.round().toString(),
                        ),
                        Slider(
                          value: topK,
                          min: 1,
                          max: 100,
                          divisions: 99,
                          onChanged: (value) {
                            setModalState(() {
                              topK = value;
                            });
                          },
                        ),
                        const SizedBox(height: 12),
                        _SliderLabel(
                          label: 'Length filter',
                          value:
                              '${lengthMin.round()} to ${lengthMax.round() >= _sliderMaxLength ? 'No max' : lengthMax.round()} chars',
                        ),
                        RangeSlider(
                          values: RangeValues(lengthMin, lengthMax),
                          min: 0,
                          max: _sliderMaxLength.toDouble(),
                          divisions: _sliderMaxLength ~/ 25,
                          onChanged: (values) {
                            setModalState(() {
                              lengthMin = values.start;
                              lengthMax = values.end;
                            });
                          },
                        ),
                        const SizedBox(height: 12),

                        Text(
                          'NSFW filter',
                          style: GoogleFonts.inter(
                            color: DreamscapeColors.textPrimary,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 8),
                        DropdownButtonFormField<String>(
                          initialValue: nsfwFilter,
                          dropdownColor: DreamscapeColors.surfaceDark,
                          decoration: const InputDecoration(
                            border: OutlineInputBorder(),
                            isDense: true,
                          ),
                          items: [
                            DropdownMenuItem(
                              value: 'all',
                              child: Text(
                                'All dreams',
                                style: GoogleFonts.inter(
                                  color: DreamscapeColors.textPrimary,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                            DropdownMenuItem(
                              value: 'sfw_only',
                              child: Text(
                                'SFW only',
                                style: GoogleFonts.inter(
                                  color: DreamscapeColors.textPrimary,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                            DropdownMenuItem(
                              value: 'nsfw_only',
                              child: Text(
                                'NSFW only',
                                style: GoogleFonts.inter(
                                  color: DreamscapeColors.textPrimary,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                            ),
                          ],
                          onChanged: (value) {
                            if (value == null) return;
                            setModalState(() {
                              nsfwFilter = value;
                            });
                          },
                        ),

                        const SizedBox(height: 16),
                        Text(
                          'Advanced Search Settings',
                          style: GoogleFonts.inter(
                            color: DreamscapeColors.amethystSmoke,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                        const SizedBox(height: 16),

                        _SliderLabel(
                          label:
                              'Hybrid Search: lexical search pool size (lex_k)',
                          value: lexK.round().toString(),
                        ),
                        Slider(
                          value: lexK,
                          min: 1,
                          max: 200,
                          divisions: 199,
                          onChanged: (value) {
                            setModalState(() {
                              lexK = value;
                            });
                          },
                        ),

                        _SliderLabel(
                          label:
                              'Hybrid Search: vector search pool size (vec_k)',
                          value: vecK.round().toString(),
                        ),
                        Slider(
                          value: vecK,
                          min: 1,
                          max: 200,
                          divisions: 199,
                          onChanged: (value) {
                            setModalState(() {
                              vecK = value;
                            });
                          },
                        ),

                        _SliderLabel(
                          label: 'Hybrid Search: alpha (lex weight)',
                          value: alpha.toStringAsFixed(2),
                        ),
                        Slider(
                          value: alpha,
                          min: 0,
                          max: 1,
                          divisions: 100,
                          onChanged: (value) {
                            setModalState(() {
                              alpha = value;
                            });
                          },
                        ),

                        _SliderLabel(
                          label: 'Hybrid Search (RRF): k',
                          value: rrf_k.toStringAsFixed(0),
                        ),
                        Slider(
                          value: rrf_k,
                          min: 1,
                          max: 100,
                          divisions: 100,
                          onChanged: (value) {
                            setModalState(() {
                              rrf_k = value;
                            });
                          },
                        ),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.end,
                          children: [
                            TextButton(
                              onPressed: () => Navigator.of(context).pop(),
                              child: const Text('Cancel'),
                            ),
                            const SizedBox(width: 8),
                            FilledButton(
                              onPressed: () {
                                final maxValue = lengthMax.round();
                                Navigator.of(context).pop(
                                  DreamSearchParams(
                                    mode: mode,
                                    topK: topK.round().clamp(1, 100).toInt(),
                                    lengthMinChars: lengthMin
                                        .round()
                                        .clamp(0, _sliderMaxLength)
                                        .toInt(),
                                    lengthMaxChars: maxValue >= _sliderMaxLength
                                        ? null
                                        : maxValue,
                                    alpha: alpha,
                                    lexK: lexK.round().clamp(1, 200).toInt(),
                                    vecK: vecK.round().clamp(1, 200).toInt(),
                                    nsfwFilter: nsfwFilter,
                                    rrf_k: rrf_k.round().clamp(1, 100).toInt(),
                                  ),
                                );
                              },
                              child: const Text('Save settings'),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            );
          },
        );
      },
    );

    if (updated != null && mounted) {
      setState(() {
        _searchParams = updated;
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
    final content = _hasSearched ? _buildResultsView() : _buildHomeView();

    return Scaffold(
      backgroundColor: DreamscapeColors.background,
      body: Stack(
        children: [content, if (_isSearching) _buildSearchLoadingOverlay()],
      ),
    );
  }

  Widget _buildSearchLoadingOverlay() {
    return Positioned.fill(
      child: IgnorePointer(
        child: Container(
          color: DreamscapeColors.background.withValues(alpha: 0.72),
          child: Center(
            child: LiquidGlassContainer(
              blur: 18,
              backgroundColor: DreamscapeColors.glassDark,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(color: DreamscapeColors.borderSubtle),
              padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 24),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  CircularProgressIndicator(
                    valueColor: AlwaysStoppedAnimation<Color>(
                      DreamscapeColors.pinkOrchid,
                    ),
                  ),
                  const SizedBox(height: 14),
                  Text(
                    'Searching dreams...',
                    style: GoogleFonts.inter(
                      color: DreamscapeColors.textPrimary,
                      fontSize: 15,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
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
              // if (_loadingCount)
              //   Text(
              //     '... dreams searchable',
              //     style: GoogleFonts.inter(
              //       fontSize: 15,
              //       color: DreamscapeColors.textSecondary,
              //       fontWeight: FontWeight.w400,
              //       letterSpacing: 0.5,
              //     ),
              //   ),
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
              const SizedBox(height: 12),
              _buildSearchParamSummary(),
              const SizedBox(height: 40),
              _buildSearchBar(expanded: false),
              const SizedBox(height: 32),
              _buildSearchButtons(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildSearchParamSummary() {
    final maxLabel = _searchParams.lengthMaxChars?.toString() ?? 'No max';

    return Text(
      '${_searchParams.mode} • top_k=${_searchParams.topK} • len=${_searchParams.lengthMinChars}~$maxLabel • ${_searchParams.nsfwFilter}',
      style: GoogleFonts.inter(
        color: DreamscapeColors.textTertiary,
        fontSize: 12,
        fontWeight: FontWeight.w500,
      ),
      textAlign: TextAlign.center,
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
      padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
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
            // borderRadius: BorderRadius.circular(16),
            child: _buildLogo(size: 36),
          ),
          const SizedBox(width: 24),
          Expanded(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 760),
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
              onChanged: (_) => setState(() {}),
              onSubmitted: (_) => _performSearch(),
            ),
          ),
          IconButton(
            tooltip: 'Search settings',
            icon: Icon(
              Icons.tune_rounded,
              color: DreamscapeColors.lilac,
              size: 20,
            ),
            onPressed: _openSearchSettings,
          ),
          if (_searchController.text.isNotEmpty)
            IconButton(
              tooltip: 'Clear query',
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
          const SizedBox(width: 6),
        ],
      ),
    );
  }

  Widget _buildSearchButtons() {
    return Wrap(
      spacing: 16,
      runSpacing: 12,
      alignment: WrapAlignment.center,
      children: [
        _buildButton('Dreamscape Search', _performSearch, isPrimary: true),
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
    return HoverTapSurface(
      onTap: onPressed,
      borderRadius: BorderRadius.circular(20),
      child: LiquidGlassContainer(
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
      ),
    );
  }

  Widget _buildResultsList() {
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
                'Try different keywords or adjust search settings',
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
      itemCount: _results.length,
      itemBuilder: (context, index) {
        final result = _results[index];
        return Container(
          margin: const EdgeInsets.only(bottom: 26.0),
          child: _buildResultItem(result),
        );
      },
    );
  }

  Widget _buildResultItem(SearchResult result) {
    return GestureDetector(
      // minWidth: 0.0,
      // padding: EdgeInsets.zero,
      onTap: () => _openDreamPage(
        dreamId: result.dreamId,
        initialText: result.snippet,
        initialNsfw: result.isNsfw,
      ),
      child: LiquidGlassContainer(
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
                        'https://dreamscape-f5bcc.web.app/',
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
                if (result.isNsfw) ...[
                  const SizedBox(width: 8),
                  const NsfwBadge(size: 24),
                ],
              ],
            ),
            const SizedBox(height: 16),
            Column(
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
            const SizedBox(height: 16),
            Wrap(
              spacing: 10,
              runSpacing: 10,
              crossAxisAlignment: WrapCrossAlignment.center,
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
                        '${(result.score * 100).toStringAsFixed(0)}%',
                        style: GoogleFonts.inter(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: DreamscapeColors.lilac,
                        ),
                      ),
                    ],
                  ),
                ),
                _buildShareButton(result),
                _buildGraphButton(result),
                _buildAnalyseButton(result),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildShareButton(SearchResult result) {
    return HoverTapSurface(
      onTap: () => shareDreamLink(context, result.dreamId),
      borderRadius: BorderRadius.circular(14),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
          color: DreamscapeColors.lilac.withValues(alpha: 0.15),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: DreamscapeColors.lilac.withValues(alpha: 0.4),
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.share, size: 15, color: DreamscapeColors.lilac),
            const SizedBox(width: 7),
            Text(
              'Share',
              style: GoogleFonts.inter(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: DreamscapeColors.lilac,
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildGraphButton(SearchResult result) {
    return HoverTapSurface(
      onTap: () => Navigator.push(
        context,
        MaterialPageRoute(
          builder: (_) => DreamGraphPage(
            dreamId: result.dreamId,
            initialSnippet: result.snippet,
            initialIsNsfw: result.isNsfw,
            searchQuery: _lastQuery,
          ),
        ),
      ),
      borderRadius: BorderRadius.circular(14),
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
    );
  }

  Widget _buildAnalyseButton(SearchResult result) {
    final isAnalysing = _analysingDreamId == result.dreamId;

    return HoverTapSurface(
      onTap: isAnalysing ? null : () => _analyseAndShowResults(result),
      borderRadius: BorderRadius.circular(14),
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

      _showAnalysisDialog(response);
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

  void _openDreamPage({
    required String dreamId,
    String? initialText,
    bool? initialNsfw,
  }) {
    Navigator.of(context).pushNamed(
      '/dream/$dreamId',
      arguments: DreamDetailPageArgs(
        initialText: initialText,
        initialNsfw: initialNsfw,
      ),
    );
  }
}

class _SliderLabel extends StatelessWidget {
  final String label;
  final String value;

  const _SliderLabel({required this.label, required this.value});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        Expanded(
          child: Text(
            label,
            style: GoogleFonts.inter(
              color: DreamscapeColors.textPrimary,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
        Text(
          value,
          style: GoogleFonts.inter(color: DreamscapeColors.textSecondary),
        ),
      ],
    );
  }
}
