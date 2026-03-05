import 'search_result.dart';

class SearchPage {
  final List<SearchResult> results;
  final int batchSize;
  final int offset;
  final int nextOffset;
  final bool hasMore;

  const SearchPage({
    required this.results,
    required this.batchSize,
    required this.offset,
    required this.nextOffset,
    required this.hasMore,
  });

  factory SearchPage.fromMap(Map<String, dynamic> map) {
    final rawResults = List<Map<String, dynamic>>.from(
      map['results'] ?? const <Map<String, dynamic>>[],
    );
    final parsedResults = rawResults.map(SearchResult.fromMap).toList();
    final batchSize =
        (map['batch_size'] as num?)?.toInt() ?? parsedResults.length;
    final offset = (map['offset'] as num?)?.toInt() ?? 0;
    final hasMore = map['has_more'] == true;
    final nextOffset =
        (map['next_offset'] as num?)?.toInt() ?? (offset + batchSize);

    return SearchPage(
      results: parsedResults,
      batchSize: batchSize,
      offset: offset,
      nextOffset: nextOffset,
      hasMore: hasMore,
    );
  }
}
