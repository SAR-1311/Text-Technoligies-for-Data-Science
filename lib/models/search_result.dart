class SearchResult {
  final String dreamId;
  final double score;
  final String snippet;

  SearchResult({
    required this.dreamId,
    required this.score,
    required this.snippet,
  });

  factory SearchResult.fromMap(Map<String, dynamic> map) {
    return SearchResult(
      dreamId: map['dream_id'] ?? '',
      score: (map['score'] ?? 0).toDouble(),
      snippet: map['snippet'] ?? '',
    );
  }
}
