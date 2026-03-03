import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:cloud_functions/cloud_functions.dart';
import '../models/search_result.dart';

class DreamService {
  static final FirebaseFunctions _functions = FirebaseFunctions.instanceFor(
    region: 'europe-west3',
  );

  static const String _searchApi =
      'https://dream-search-api-389379837717.europe-west3.run.app/search';

  static Future<List<SearchResult>> search(
    String query, {
    int topK = 20,
  }) async {
    final res = await http.post(
      Uri.parse(_searchApi),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'query': query, 'top_k': topK, 'alpha': 0.5}),
    );

    if (res.statusCode != 200) {
      throw Exception('Search failed: ${res.statusCode} ${res.body}');
    }

    final data = jsonDecode(res.body) as Map<String, dynamic>;
    final raw = List<Map<String, dynamic>>.from(data['results'] ?? []);

    for (final r in raw) {
      print('RAW SEARCH RESULT: $r');
    }

    return raw.map((r) {
      return SearchResult.fromMap({
        'dream_id': (r['id'] ?? '').toString(),
        'snippet': (r['text'] ?? r['text_snippet'] ?? '').toString(),
        'score': (r['combined_score'] ?? r['final_score'] ?? 0.0),
      });
    }).toList();
  }

  static Future<Map<String, dynamic>> addDream(String text) async {
    final callable = _functions.httpsCallable('add_dream');
    final result = await callable.call({'text': text});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> updateDream(
    String dreamId,
    String text,
  ) async {
    final callable = _functions.httpsCallable('update_dream');
    final result = await callable.call({'dream_id': dreamId, 'text': text});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> deleteDream(String dreamId) async {
    final callable = _functions.httpsCallable('delete_dream');
    final result = await callable.call({'dream_id': dreamId});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> getDream(String dreamId) async {
    try {
      final callable = _functions.httpsCallable('get_dream');
      final result = await callable.call({'dream_id': dreamId});
      return Map<String, dynamic>.from(result.data);
    } catch (e) {
      throw Exception('get_dream failed for id=$dreamId: $e');
    }
  }

  static Future<Map<String, dynamic>> listDreams({
    int limit = 20,
    int offset = 0,
  }) async {
    final callable = _functions.httpsCallable('list_dreams');
    final result = await callable.call({'limit': limit, 'offset': offset});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> analyseDream(String dreamId) async {
    final id = dreamId.trim();
    if (id.isEmpty) {
      throw Exception("Dream id is empty.");
    }

    final callable = FirebaseFunctions.instanceFor(
      region: 'europe-west3', // MUST match backend
    ).httpsCallable('analyse_dream');

    final result = await callable.call({'id': id}); // IMPORTANT

    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> getRandomDream() async {
    final callable = _functions.httpsCallable('random_dream');
    final result = await callable.call({});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> getDreamCount() async {
    final callable = _functions.httpsCallable('get_dream_count');
    final result = await callable.call({});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> findRelatedDreams(
    String dreamId, {
    int topK = 8,
  }) async {
    final callable = _functions.httpsCallable('find_related_dreams');
    final result = await callable.call({'dream_id': dreamId, 'top_k': topK});
    return Map<String, dynamic>.from(result.data);
  }
}
