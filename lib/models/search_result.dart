class SearchResult {
  /// This is the dream identifier used by backend.
  /// Your Firebase function expects: { "id": "<dream_id>" }
  final String dreamId;

  /// BM25 score (or relevance score)
  final double score;

  /// Snippet shown in UI
  final String snippet;

  SearchResult({
    required this.dreamId,
    required this.score,
    required this.snippet,
  });

  /// Convenience: use result.id everywhere (less confusion in UI/buttons)
  String get id => dreamId;

  /// Robust parsing: handles keys dream_id, id, or url/path like "dream/cf0db4a1"
  factory SearchResult.fromMap(Map<String, dynamic> map) {
    // 1) most common
    String id = (map['dream_id'] ?? map['id'] ?? '').toString().trim();

    // 2) fallback from url/path like "dream/cf0db4a1" or full URL
    if (id.isEmpty) {
      final url = (map['url'] ?? map['path'] ?? '').toString();
      if (url.isNotEmpty) {
        final parts = url.split('/');
        id = parts.isNotEmpty ? parts.last.trim() : '';
      }
    }

    // score can be int/double/string depending on backend
    final scoreRaw = map['score'];
    final score = (scoreRaw is num)
        ? scoreRaw.toDouble()
        : double.tryParse(scoreRaw?.toString() ?? '') ?? 0.0;

    return SearchResult(
      dreamId: id,
      score: score,
      snippet: (map['snippet'] ?? map['text'] ?? '').toString(),
    );
  }

  Map<String, dynamic> toMap() {
    return {
      'dream_id': dreamId,
      'score': score,
      'snippet': snippet,
    };
  }
}
