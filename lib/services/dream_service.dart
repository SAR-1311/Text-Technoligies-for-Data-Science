import 'package:cloud_functions/cloud_functions.dart';
import '../models/search_result.dart';

class DreamService {
  static final FirebaseFunctions _functions = FirebaseFunctions.instanceFor(
    region: 'europe-west3',
  );

  static Future<List<SearchResult>> search(String query, {int topK = 20}) async {
    final callable = _functions.httpsCallable('bm25_search');
    final result = await callable.call({'query': query, 'top_k': topK});

    print("dream search result: ${result.data}");

    if (result.data['error'] != null) {
      throw Exception(result.data['error']);
    }

    final results = List<Map<String, dynamic>>.from(result.data['results'] ?? []);
    return results.map((r) => SearchResult.fromMap(r)).toList();
  }

  static Future<Map<String, dynamic>> addDream(String text) async {
    final callable = _functions.httpsCallable('add_dream');
    final result = await callable.call({'text': text});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> updateDream(String dreamId, String text) async {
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
    final callable = _functions.httpsCallable('get_dream');
    final result = await callable.call({'dream_id': dreamId});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> listDreams({int limit = 20, int offset = 0}) async {
    final callable = _functions.httpsCallable('list_dreams');
    final result = await callable.call({'limit': limit, 'offset': offset});
    return Map<String, dynamic>.from(result.data);
  }

  static Future<Map<String, dynamic>> analyseDream(String dreamId) async {
    // Note: analyse_dream uses europe-west4 for Gemini
    final callable = FirebaseFunctions.instanceFor(region: 'europe-west4')
        .httpsCallable('analyse_dream');
    final result = await callable.call({'dream_id': dreamId});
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
}
