class SearchResult {
  final String dreamId;
  final double score;
  final String snippet;

  SearchResult({
    required this.dreamId,
    required this.score,
    required this.snippet,
  });

  String get id => dreamId;

  factory SearchResult.fromMap(Map<String, dynamic> map) {
    final id = (map['dream_id'] ?? map['id'] ?? '').toString().trim();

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