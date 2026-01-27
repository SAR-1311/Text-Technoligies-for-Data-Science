class Dream {
  final String title;
  final String selftext;
  final String analysis;

  Dream({required this.title, required this.selftext, required this.analysis});

  factory Dream.fromMap(Map<String, dynamic> map) {
    return Dream(
      title: map['title'] ?? 'No Title',
      selftext: map['selftext'] ?? '',
      analysis: map['analysis'] ?? 'Analysis not available',
    );
  }
}
