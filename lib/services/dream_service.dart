import 'package:cloud_functions/cloud_functions.dart';
import 'package:flutter/foundation.dart';

import '../models/search_result.dart';

typedef DreamCallableInvoker =
    Future<Map<String, dynamic>> Function(
      String functionName,
      Map<String, dynamic> data,
    );

class DreamService {
  static final FirebaseFunctions _functions = FirebaseFunctions.instanceFor(
    region: 'europe-west3',
  );

  static DreamCallableInvoker? _testCallableInvoker;

  @visibleForTesting
  static void setTestCallableInvoker(DreamCallableInvoker? invoker) {
    _testCallableInvoker = invoker;
  }

  static Future<Map<String, dynamic>> _callFunction(
    String functionName,
    Map<String, dynamic> data,
  ) async {
    if (_testCallableInvoker != null) {
      return _testCallableInvoker!(functionName, data);
    }

    final callable = _functions.httpsCallable(functionName);
    final result = await callable.call(data);

    return Map<String, dynamic>.from(result.data);
  }

  static Future<List<SearchResult>> search(
    String query, {
    int topK = 20,
  }) async {
    final data = await _callFunction('search', {
      'query': query,
      'top_k': topK,
      'mode': 'indexed',
    });

    if (data['error'] != null) {
      throw Exception(data['error']);
    }

    final raw = List<Map<String, dynamic>>.from(data['results'] ?? const []);

    return raw.map(SearchResult.fromMap).toList();
  }

  static Future<Map<String, dynamic>> addDream(String text) {
    return _callFunction('add_dream', {'text': text});
  }

  static Future<Map<String, dynamic>> updateDream(String dreamId, String text) {
    return _callFunction('update_dream', {'dream_id': dreamId, 'text': text});
  }

  static Future<Map<String, dynamic>> findRelatedDreams(
    String dreamId, {
    int topK = 8,
  }) async {
    final callable = _functions.httpsCallable('find_related_dreams');
    final result = await callable.call({'dream_id': dreamId, 'top_k': topK});
    return Map<String, dynamic>.from(result.data);
  }


  static Future<Map<String, dynamic>> deleteDream(String dreamId) {
    return _callFunction('delete_dream', {'dream_id': dreamId});
  }

  static Future<Map<String, dynamic>> getDream(String dreamId) {
    return _callFunction('get_dream', {'dream_id': dreamId});
  }

  static Future<Map<String, dynamic>> listDreams({
    int limit = 20,
    int offset = 0,
  }) {
    return _callFunction('list_dreams', {'limit': limit, 'offset': offset});
  }

  static Future<Map<String, dynamic>> analyseDream(String dreamId) {
    return _callFunction('analyse_dream', {'dream_id': dreamId});
  }

  static Future<Map<String, dynamic>> getRandomDream() {
    return _callFunction('random_dream', {});
  }

  static Future<Map<String, dynamic>> getDreamCount() {
    return _callFunction('get_dream_count', {});
  }
}

  static Future<Map<String, dynamic>> deleteDream(String dreamId) {
    return _callFunction('delete_dream', {'dream_id': dreamId});
  }

  static Future<Map<String, dynamic>> getDream(String dreamId) {
    return _callFunction('get_dream', {'dream_id': dreamId});
  }

  static Future<Map<String, dynamic>> listDreams({
    int limit = 20,
    int offset = 0,
  }) {
    return _callFunction('list_dreams', {'limit': limit, 'offset': offset});
  }

  static Future<Map<String, dynamic>> analyseDream(String dreamId) {
    return _callFunction('analyse_dream', {'dream_id': dreamId});
  }

  static Future<Map<String, dynamic>> getRandomDream() {
    return _callFunction('random_dream', {});
  }

  static Future<Map<String, dynamic>> getDreamCount() {
    return _callFunction('get_dream_count', {});
  }
}
