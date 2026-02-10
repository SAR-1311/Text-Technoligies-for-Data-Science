import 'package:cloud_functions/cloud_functions.dart';
class DreamsService {
  static final _functions =
      FirebaseFunctions.instanceFor(region: "europe-west3");

  static Future<String> analyseDream(String dreamId) async {
    final callable = _functions.httpsCallable("analyse_dream");

    final result = await callable.call({
      "id": dreamId,
    });

    final data = Map<String, dynamic>.from(result.data);

    if (data["error"] != null) {
      throw Exception(data["error"]);
    }

    return data["analysis"] as String;
  }
}
