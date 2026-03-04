class SearchResult {
  final String dreamId;
  final double score;
  final String snippet;
  final bool isNsfw;

  SearchResult({
    required this.dreamId,
    required this.score,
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
      snippet: (map['snippet'] ?? map['text'] ?? map['content'] ?? '').toString(),
      isNsfw: map['nsfw'] == true,
    );
  }

  Map<String, dynamic> toMap() {
    return {
      'dream_id': dreamId,
      'score': score,
      'snippet': snippet,
      'nsfw': isNsfw,
    };
  }
}
