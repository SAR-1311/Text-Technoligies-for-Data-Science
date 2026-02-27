import 'dart:convert';
import 'package:http/http.dart' as http;
import 'package:cloud_functions/cloud_functions.dart';
import '../models/search_result.dart';

class DreamService {
  static final FirebaseFunctions _functions = FirebaseFunctions.instanceFor(
    region: "europe-west3",
  );

  static const String _searchApi =
      "https://dream-search-api-389379837717.europe-west3.run.app/search";

  static Future<List<SearchResult>> search(
    String query, {
    int topK = 20,
  }) async {
    final res = await http.post(
      Uri.parse(_searchApi),
      headers: {"Content-Type": "application/json"},
      body: jsonEncode({"query": query, "top_k": topK, "alpha": 0.5}),
    );

    if (res.statusCode != 200) {
      throw Exception("Search failed: ${res.statusCode} ${res.body}");
    }

    final data = jsonDecode(res.body) as Map<String, dynamic>;
    final raw = List<Map<String, dynamic>>.from(data["results"] ?? []);

    return raw
        .map(
          (r) => SearchResult.fromMap({
            "dream_id": (r["id"] ?? "").toString(),
            "snippet": (r["text"] ?? r["text_snippet"] ?? "").toString(),
            "score": (r["combined_score"] ?? r["final_score"] ?? 0.0),
          }),
        )
        .toList();
  }

  static Future<String> analyseDream(String dreamId) async {
    final callable = _functions.httpsCallable("analyse_dream");
    final result = await callable.call({"id": dreamId});
    final data = Map<String, dynamic>.from(result.data);

    if (data["error"] != null) {
      throw Exception(data["error"]);
    }
    return data["analysis"] as String;
  }
}

