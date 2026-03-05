class SearchResult {
  static const List<String> scoreKeys = [
    'score',
    'lex_score',
    'semantic_similarity',
  ];

  final String dreamId;
  final double score;
  final double? lexScore;
  final double? semanticSimilarity;
  final String snippet;
  final bool isNsfw;

  SearchResult({
    required this.dreamId,
    required this.score,
    this.lexScore,
    this.semanticSimilarity,
    required this.snippet,
    this.isNsfw = false,
  });

  String get id => dreamId;

  factory SearchResult.fromMap(Map<String, dynamic> map) {
    String id = (map['dream_id'] ?? map['id'] ?? '').toString().trim();

    if (id.isEmpty) {
      final url = (map['url'] ?? map['path'] ?? '').toString();
      if (url.isNotEmpty) {
        final parts = url.split('/');
        id = parts.isNotEmpty ? parts.last.trim() : '';
      }
    }

    final scoreRaw = map['score'] ?? map['hybrid_score'] ?? map['similarity'];
    final score = (scoreRaw is num)
        ? scoreRaw.toDouble()
        : double.tryParse(scoreRaw?.toString() ?? '') ?? 0.0;

    return SearchResult(
      dreamId: id,
      score: score,
      lexScore: _toDoubleOrNull(map['lex_score']),
      semanticSimilarity: _toDoubleOrNull(map['semantic_similarity']),
      snippet: (map['snippet'] ?? map['text'] ?? map['content'] ?? '')
          .toString(),
      isNsfw: map['nsfw'] == true,
    );
  }

  Map<String, dynamic> toMap() {
    return {
      'dream_id': dreamId,
      'score': score,
      if (lexScore != null) 'lex_score': lexScore,
      if (semanticSimilarity != null) 'semantic_similarity': semanticSimilarity,
      'snippet': snippet,
      'nsfw': isNsfw,
    };
  }

  static double? _toDoubleOrNull(dynamic value) {
    if (value == null) {
      return null;
    }
    if (value is num) {
      return value.toDouble();
    }
    return double.tryParse(value.toString());
  }
}
