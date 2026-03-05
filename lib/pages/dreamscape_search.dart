import 'dart:math' as math;

import 'package:Dreamscape/theme/text.dart';
import 'package:flutter/material.dart';
import 'package:flutter_markdown/flutter_markdown.dart';
import 'package:google_fonts/google_fonts.dart';

import '../models/dream_search_params.dart';
import '../models/search_result.dart';
import '../services/dream_service.dart';
import '../theme/colors.dart';
import '../utils/dream_links.dart';
import '../widgets/dream_form.dart';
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

class _DreamscapeSearchState extends State<DreamscapeSearch>
    with SingleTickerProviderStateMixin {
  static const int _sliderMaxLength = 10000;
  static const List<String> _dreamEmojis = [
    '🦄',
    '🧚',
    '🧞',
    '🧙',
    '🧝',
    '🐉',
    '🌈',
    '🫧',
    '🔮',
    '✨',
    '🌟',
    '⭐',
    '🌠',
    '💭',
    '😴',
    '🛌',
    '💤',
    '☁️',
    '🌌',
    '🌫️',
    '🌙',
    '🌕',
    '🌒',
    '🌘',
  ];

  final TextEditingController _searchController = TextEditingController();
  final FocusNode _focusNode = FocusNode();
  late final AnimationController _homeAnimationController;
  late final List<_EmojiParticle> _emojiParticles;

  bool _isSearching = false;
  bool _hasSearched = false;
  List<SearchResult> _results = [];
  String? _error;
  String _lastQuery = '';
  String? _analysingDreamId;
  bool _isLoadingMore = false;
  bool _hasMore = false;
  int _nextOffset = 0;
  double? _timeLex;
  double? _timeVec;
  double? _runtimeSeconds;
  int _dreamCount = 0;
  bool _loadingCount = true;

  DreamSearchParams _searchParams = DreamSearchParams.defaults();

  String _shortId(String id) {
    if (id.isEmpty) return 'unknown';
    return id.length <= 8 ? id : id.substring(0, 8);
  }

  List<_EmojiParticle> _buildEmojiParticles() {
    final random = math.Random();
    return List<_EmojiParticle>.generate(42, (_) {
      return _EmojiParticle(
        emoji: _dreamEmojis[random.nextInt(_dreamEmojis.length)],
        x: random.nextDouble(),
        y: random.nextDouble(),
        speed: 0.04 + random.nextDouble() * 0.09,
        sway: 0.01 + random.nextDouble() * 0.03,
        size: 16 + random.nextDouble() * 16,
        phase: random.nextDouble() * 2 * math.pi,
        opacity: 0.18 + random.nextDouble() * 0.28,
      );
    });
  }

  String _buildTimingSummary() {
    final lex = _timeLex;
    final vec = _timeVec;
    final runtime = _runtimeSeconds;
    final segments = <String>[];

    if (lex != null) {
      segments.add('lex ${(lex * 1000).toStringAsFixed(0)}ms');
    }
    if (vec != null) {
      segments.add('vec ${(vec * 1000).toStringAsFixed(0)}ms');
    }

    final duration = (lex ?? 0) + (vec ?? 0);
    if (duration > 0 && _results.isNotEmpty) {
      final speed = _results.length / duration;
      segments.add('${speed.toStringAsFixed(1)} results/s');
    } else if (runtime != null && runtime > 0 && _results.isNotEmpty) {
      final speed = _results.length / runtime;
      segments.add('${speed.toStringAsFixed(1)} results/s');
    }

    if (segments.isEmpty && runtime != null) {
      segments.add('runtime ${(runtime * 1000).toStringAsFixed(0)}ms');
    }

    return segments.join(' • ');
  }

  @override
  void initState() {
    super.initState();
    _emojiParticles = _buildEmojiParticles();
    _homeAnimationController = AnimationController(
      vsync: this,
      duration: const Duration(seconds: 42),
    )..repeat();
    _loadDreamCount();
  }

  @override
  void dispose() {
    _homeAnimationController.dispose();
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
        _hasMore = false;
        _nextOffset = 0;
        _timeLex = null;
        _timeVec = null;
        _runtimeSeconds = null;
      });
    } catch (e) {
      setState(() {
        _error = e.toString();
        _results = [];
        _hasSearched = true;
        _hasMore = false;
        _nextOffset = 0;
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

    await _runSearch(query, reset: true);
  }

  Future<void> _runSearch(String query, {required bool reset}) async {
    final requestOffset = reset ? 0 : _nextOffset;

    setState(() {
      _isSearching = reset;
      _isLoadingMore = !reset;
      _error = null;
      _lastQuery = query;
    });

    try {
      final page = await DreamService.search(
        query,
        params: _searchParams,
        offset: requestOffset,
      );
      final inferredHasMore =
          page.hasMore ||
          (page.results.length >= _searchParams.batchSize &&
              page.results.isNotEmpty);
      final resolvedNextOffset = page.results.isEmpty
          ? requestOffset
          : requestOffset + page.results.length;

      final combinedResults = reset
          ? page.results
          : [..._results, ...page.results];

      setState(() {
        _results = combinedResults;
        _hasSearched = true;
        _hasMore = inferredHasMore;
        _nextOffset = resolvedNextOffset;
        _timeLex = page.timeLex;
        _timeVec = page.timeVec;
        _runtimeSeconds = page.runtimeSeconds;
      });
    } catch (e) {
      setState(() {
        _error = e.toString();
        if (reset) {
          _results = [];
          _hasSearched = true;
          _hasMore = false;
          _nextOffset = 0;
        }
      });
    } finally {
      if (mounted) {
        setState(() {
          _isSearching = false;
          _isLoadingMore = false;
        });
      }
    }
  }

  Future<void> _loadMore() async {
    if (_isLoadingMore || !_hasMore || _lastQuery.isEmpty) {
      return;
    }
    await _runSearch(_lastQuery, reset: false);
  }

  Future<void> _openSearchSettings() async {
    final updated = await showDialog<DreamSearchParams>(
      context: context,
      builder: (context) {
        String mode = _searchParams.mode;
        String nsfwFilter = _searchParams.nsfwFilter;
        double batchSize = _searchParams.batchSize.toDouble();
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
                boxShadow: [
                  BoxShadow(
                    color: Colors.black.withValues(alpha: 0.58),
                    blurRadius: 40,
                    spreadRadius: 4,
                    offset: const Offset(0, 20),
                  ),
                  BoxShadow(
                    color: DreamscapeColors.shadowDark.withValues(alpha: 0.9),
                    blurRadius: 20,
                    spreadRadius: 1,
                    offset: const Offset(0, 8),
                  ),
                ],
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
                                batchSize: batchSize.round(),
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
                          label: 'Batch Size',
                          value: batchSize.round().toString(),
                        ),
                        Slider(
                          value: batchSize,
                          min: 1,
                          max: 100,
                          divisions: 99,
                          onChanged: (value) {
                            setModalState(() {
                              batchSize = value;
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
                                    batchSize: batchSize
                                        .round()
                                        .clamp(1, 100)
                                        .toInt(),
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
      if (_hasSearched && _searchController.text.trim().isNotEmpty) {
        await _runSearch(_searchController.text.trim(), reset: true);
      }
    }
  }

  void _clearSearch() {
    setState(() {
      _searchController.clear();
      _hasSearched = false;
      _results = [];
      _error = null;
      _lastQuery = '';
      _hasMore = false;
      _nextOffset = 0;
      _isLoadingMore = false;
      _timeLex = null;
      _timeVec = null;
      _runtimeSeconds = null;
    });
  }

  Future<void> _addDream() async {
    final result = await showDialog<bool>(
      context: context,
      builder: (context) => DreamForm(
        title: 'Add New Dream',
        submitLabel: 'Add Dream',
        onSubmit: (text) async {
          final response = await DreamService.addDream(text);
          if (response['error'] != null) {
            throw Exception(response['error']);
          }
        },
      ),
    );

    if (result == true) {
      await _refreshAfterMutation();
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Dream added successfully')));
    }
  }

  Future<void> _editDream(SearchResult result) async {
    final dreamResponse = await DreamService.getDream(result.dreamId);
    if (!mounted) return;
    if (dreamResponse['error'] != null) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Error: ${dreamResponse['error']}')),
      );
      return;
    }

    final resultSaved = await showDialog<bool>(
      context: context,
      builder: (context) => DreamForm(
        title: 'Edit Dream',
        submitLabel: 'Save Changes',
        initialText: (dreamResponse['text'] ?? result.snippet).toString(),
        onSubmit: (text) async {
          final response = await DreamService.updateDream(result.dreamId, text);
          if (response['error'] != null) {
            throw Exception(response['error']);
          }
        },
      ),
    );

    if (resultSaved == true) {
      await _refreshAfterMutation();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Dream updated successfully')),
      );
    }
  }

  Future<void> _deleteDream(SearchResult result) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => Dialog(
        backgroundColor: Colors.transparent,
        insetPadding: const EdgeInsets.symmetric(horizontal: 24, vertical: 24),
        child: SizedBox(
          width: 500.0,
          child: LiquidGlassContainer(
            backgroundColor: DreamscapeColors.surfaceDark,
            borderRadius: BorderRadius.circular(20),
            border: Border.all(color: DreamscapeColors.borderSubtle),
            padding: const EdgeInsets.all(20),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'Delete Dream',
                  style: GoogleFonts.inter(
                    fontSize: 18,
                    fontWeight: FontWeight.w600,
                    color: DreamscapeColors.textPrimary,
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  'Are you sure you want to delete this dream? This action cannot be undone.',
                  style: GoogleFonts.inter(
                    fontSize: 14,
                    color: DreamscapeColors.textSecondary,
                    height: 1.4,
                  ),
                ),
                const SizedBox(height: 20),
                Row(
                  mainAxisAlignment: MainAxisAlignment.end,
                  children: [
                    TextButton(
                      onPressed: () => Navigator.of(context).pop(false),
                      child: Text(
                        'Cancel',
                        style: GoogleFonts.inter(
                          color: DreamscapeColors.textSecondary,
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    TextButton(
                      onPressed: () => Navigator.of(context).pop(true),
                      style: TextButton.styleFrom(
                        foregroundColor: Colors.red.shade300,
                      ),
                      child: const Text('Delete'),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
      ),
    );

    if (confirmed != true) return;

    final response = await DreamService.deleteDream(result.dreamId);
    if (!mounted) return;
    if (response['error'] != null) {
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text('Error: ${response['error']}')));
      return;
    }

    await _refreshAfterMutation();
    if (!mounted) return;
    ScaffoldMessenger.of(
      context,
    ).showSnackBar(const SnackBar(content: Text('Dream deleted successfully')));
  }

  Future<void> _refreshAfterMutation() async {
    await _loadDreamCount();
    final activeQuery = _searchController.text.trim();
    if (_hasSearched && activeQuery.isNotEmpty) {
      await _runSearch(activeQuery, reset: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final content = _hasSearched ? _buildResultsView() : _buildHomeView();

    return Scaffold(
      backgroundColor: DreamscapeColors.background,
      body: Stack(
        children: [content, if (_isSearching) _buildSearchLoadingOverlay()],
      ),
      floatingActionButton: !_hasSearched
          ? FloatingActionButton(
              onPressed: _addDream,
              backgroundColor: DreamscapeColors.pinkOrchid,
              foregroundColor: DreamscapeColors.surfaceDark,
              child: const Icon(Icons.add),
            )
          : null,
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
      child: Stack(
        children: [
          Positioned.fill(child: _buildFloatingEmojiBackground()),
          Center(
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
        ],
      ),
    );
  }

  Widget _buildSearchParamSummary() {
    final maxLabel = _searchParams.lengthMaxChars?.toString() ?? 'No max';

    return Text(
      '${_searchParams.mode} • batch=${_searchParams.batchSize} • len=${_searchParams.lengthMinChars}~$maxLabel • ${_searchParams.nsfwFilter}',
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
      child: Column(
        children: [
          Row(
            children: [
              GestureDetector(onTap: _clearSearch, child: _buildLogo(size: 36)),
              const SizedBox(width: 24),
              Expanded(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 760),
                  child: _buildSearchBar(expanded: true),
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  Widget _buildFloatingEmojiBackground() {
    return LayoutBuilder(
      builder: (context, constraints) {
        return IgnorePointer(
          child: AnimatedBuilder(
            animation: _homeAnimationController,
            builder: (context, _) {
              final t = _homeAnimationController.value;
              return Stack(
                children: _emojiParticles.map((particle) {
                  var y = particle.y - (t * particle.speed);
                  y = y - y.floorToDouble();
                  final sway =
                      math.sin((t * 2 * math.pi) + particle.phase) *
                      particle.sway;
                  final x = (particle.x + sway).clamp(0.02, 0.98);

                  return Positioned(
                    left: constraints.maxWidth * x,
                    top: constraints.maxHeight * y,
                    child: Opacity(
                      opacity: particle.opacity,
                      child: Text(
                        particle.emoji,
                        style: TextStyle(fontSize: particle.size),
                      ),
                    ),
                  );
                }).toList(),
              );
            },
          ),
        );
      },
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
    final timingSummary = _buildTimingSummary();
    final hasTimingRow = timingSummary.isNotEmpty;
    final timingIndex = hasTimingRow ? 0 : -1;
    final firstResultIndex = hasTimingRow ? 1 : 0;
    final loadMoreIndex = firstResultIndex + _results.length;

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
      itemCount: _results.length + (_hasMore ? 1 : 0) + (hasTimingRow ? 1 : 0),
      itemBuilder: (context, index) {
        if (index == timingIndex) {
          return Padding(
            padding: const EdgeInsets.only(bottom: 16),
            child: Align(
              alignment: Alignment.centerRight,
              child: Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 12,
                  vertical: 6,
                ),
                decoration: BoxDecoration(
                  color: DreamscapeColors.lilac.withValues(alpha: 0.14),
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(
                    color: DreamscapeColors.lilac.withValues(alpha: 0.55),
                  ),
                ),
                child: Text(
                  timingSummary,
                  style: GoogleFonts.inter(
                    fontSize: 12,
                    color: DreamscapeColors.textPrimary,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
            ),
          );
        }

        if (index == loadMoreIndex) {
          return Padding(
            padding: const EdgeInsets.only(top: 6, bottom: 16),
            child: Center(
              child: _isLoadingMore
                  ? CircularProgressIndicator(
                      valueColor: AlwaysStoppedAnimation<Color>(
                        DreamscapeColors.pinkOrchid,
                      ),
                    )
                  : FilledButton(
                      onPressed: _loadMore,
                      child: const Text('Load More'),
                    ),
            ),
          );
        }
        final result = _results[index - firstResultIndex];
        return Container(
          margin: const EdgeInsets.only(bottom: 26.0),
          child: _buildResultItem(result),
        );
      },
    );
  }

  Widget _buildResultItem(SearchResult result) {
    return ClipRRect(
      borderRadius: BorderRadius.circular(24),
      child: HoverTapSurface(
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
                      color: DreamscapeColors.pinkOrchid.withValues(
                        alpha: 0.15,
                      ),
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(
                        color: DreamscapeColors.pinkOrchid.withValues(
                          alpha: 0.3,
                        ),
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
                  const SizedBox(width: 8),
                  IconButton(
                    icon: const Icon(Icons.edit, size: 18),
                    tooltip: 'Edit',
                    color: DreamscapeColors.textPrimary,
                    onPressed: () => _editDream(result),
                  ),
                  IconButton(
                    icon: const Icon(Icons.delete_outline, size: 18),
                    tooltip: 'Delete',
                    color: Colors.red.shade300,
                    onPressed: () => _deleteDream(result),
                  ),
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
                  // TODO: result.lexScore
                  //       lexScore: map["lex_score"],
                  //       semanticSimilarity: map["semantic_similarity"],
                  _buildActionBubble(
                    label: '${(result.score * 100).toStringAsFixed(0)}%',
                    icon: Icons.star_rounded,
                    accentColor: DreamscapeColors.pinkOrchid,
                    tooltipMessage: _buildScoreBreakdownTooltip(result),
                    onTap: () {},
                  ),
                  _buildActionBubble(
                    label: 'Share',
                    icon: Icons.share,
                    accentColor: DreamscapeColors.lilac,
                    onTap: () => shareDreamLink(context, result.dreamId),
                  ),
                  _buildActionBubble(
                    label: DreamScapeName.similarDreams,
                    icon: Icons.hub_outlined,
                    accentColor: DreamscapeColors.amethystSmoke,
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
                  ),
                  _buildActionBubble(
                    label: _analysingDreamId == result.dreamId
                        ? 'Analysing...'
                        : 'Analyse',
                    icon: _analysingDreamId == result.dreamId
                        ? Icons.hourglass_top_rounded
                        : Icons.psychology_rounded,
                    accentColor: DreamscapeColors.dustyGrape,
                    onTap: _analysingDreamId == result.dreamId
                        ? null
                        : () => _analyseAndShowResults(result),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildActionBubble({
    required String label,
    required IconData icon,
    required Color accentColor,
    String? tooltipMessage,
    VoidCallback? onTap,
  }) {
    final bubble = HoverTapSurface(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
        decoration: BoxDecoration(
          color: accentColor.withValues(alpha: 0.22),
          borderRadius: BorderRadius.circular(14),
          border: Border.all(
            color: accentColor.withValues(alpha: 0.75),
            width: 1,
          ),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 16, color: accentColor),
            const SizedBox(width: 8),
            Text(
              label,
              style: GoogleFonts.inter(
                fontSize: 13,
                fontWeight: FontWeight.w600,
                color: DreamscapeColors.textPrimary,
              ),
            ),
          ],
        ),
      ),
    );

    if (tooltipMessage == null || tooltipMessage.isEmpty) {
      return bubble;
    }

    return Tooltip(
      message: tooltipMessage,
      waitDuration: const Duration(milliseconds: 180),
      showDuration: const Duration(seconds: 6),
      child: bubble,
    );
  }

  String _buildScoreBreakdownTooltip(SearchResult result) {
    final rows = <String>[];

    if (result.lexScore != null) {
      rows.add('lex_score: ${result.lexScore!.toStringAsFixed(4)}');
    }
    if (result.semanticSimilarity != null) {
      rows.add(
        'semantic_similarity: ${result.semanticSimilarity!.toStringAsFixed(4)}',
      );
    }

    return rows.join('\n');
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

class _EmojiParticle {
  final String emoji;
  final double x;
  final double y;
  final double speed;
  final double sway;
  final double size;
  final double phase;
  final double opacity;

  const _EmojiParticle({
    required this.emoji,
    required this.x,
    required this.y,
    required this.speed,
    required this.sway,
    required this.size,
    required this.phase,
    required this.opacity,
  });
}
