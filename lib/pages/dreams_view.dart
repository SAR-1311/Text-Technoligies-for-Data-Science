import 'package:flutter/material.dart';
import '../services/dream_service.dart';
import '../models/search_result.dart';

class DreamsView extends StatefulWidget {
  const DreamsView({super.key});

  @override
  State<DreamsView> createState() => _DreamsViewState();
}

class _DreamsViewState extends State<DreamsView> {
  final TextEditingController _searchController = TextEditingController();
  bool _loading = false;
  String? _error;
  List<SearchResult> _results = [];

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _runSearch() async {
    final query = _searchController.text.trim();
    if (query.isEmpty) return;

    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final results = await DreamService.search(query, topK: 20);
      setState(() {
        _results = results;
      });
    } catch (e) {
      setState(() {
        _error = e.toString();
      });
    } finally {
      setState(() {
        _loading = false;
      });
    }
  }

  Future<void> _analyse(BuildContext context, SearchResult result) async {
    final id = result.dreamId.trim();

    // DEBUG: verify id is not empty
    print("Analyse clicked. dreamId='$id', score=${result.score}");

    if (id.isEmpty) {
      _showTextDialog(context, "Error", "Dream id is empty on the frontend.");
      return;
    }

    // Loading dialog
    showDialog(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Center(child: CircularProgressIndicator()),
    );

    try {
      final data = await DreamService.analyseDream(id);
      Navigator.pop(context); // close loading

      if (data["error"] != null) {
        _showTextDialog(context, "Error", data["error"].toString());
        return;
      }

      final analysis = (data["analysis"] ?? "").toString();
      final cached = (data["cached"] ?? false) == true;

      _showTextDialog(
        context,
        cached ? "Dream Analysis (cached)" : "Dream Analysis",
        analysis.isEmpty ? "No analysis returned." : analysis,
      );
    } catch (e) {
      Navigator.pop(context); // close loading
      _showTextDialog(context, "Error", e.toString());
    }
  }

  void _showTextDialog(BuildContext context, String title, String content) {
    showDialog(
      context: context,
      builder: (_) => AlertDialog(
        title: Text(title),
        content: SizedBox(
          width: 520,
          child: SingleChildScrollView(child: Text(content)),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text("Close"),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Scaffold(
      appBar: AppBar(title: const Text("Dreamscape")),
      body: Column(
        children: [
          // Search bar
          Padding(
            padding: const EdgeInsets.all(12),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _searchController,
                    onSubmitted: (_) => _runSearch(),
                    decoration: const InputDecoration(
                      hintText: "Search dreams...",
                      border: OutlineInputBorder(),
                      prefixIcon: Icon(Icons.search),
                    ),
                  ),
                ),
                const SizedBox(width: 10),
                ElevatedButton(
                  onPressed: _loading ? null : _runSearch,
                  child: _loading
                      ? const SizedBox(
                          height: 18,
                          width: 18,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Text("Search"),
                ),
              ],
            ),
          ),

          if (_error != null)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Text(_error!, style: const TextStyle(color: Colors.red)),
            ),

          // Results list
          Expanded(
            child: _results.isEmpty
                ? Center(
                    child: Text(
                      _loading ? "Searching..." : "No results",
                      style: theme.textTheme.titleMedium,
                    ),
                  )
                : ListView.builder(
                    itemCount: _results.length,
                    itemBuilder: (context, index) {
                      final r = _results[index];

                      return Card(
                        margin: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 8,
                        ),
                        child: Padding(
                          padding: const EdgeInsets.all(14),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              // Title line (show id)
                              Text(
                                "Dream ${r.dreamId}",
                                style: theme.textTheme.titleMedium,
                              ),
                              const SizedBox(height: 8),

                              // Snippet
                              Text(
                                r.snippet,
                                maxLines: 3,
                                overflow: TextOverflow.ellipsis,
                              ),
                              const SizedBox(height: 12),

                              // Footer row: score + Analyse button
                              Row(
                                children: [
                                  Chip(
                                    label: Text(
                                      "${(r.score * 100).toStringAsFixed(0)}%",
                                    ),
                                  ),
                                  const Spacer(),
                                  ElevatedButton.icon(
                                    onPressed: () => _analyse(context, r),
                                    icon: const Icon(Icons.psychology),
                                    label: const Text("Analyse"),
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      );
                    },
                  ),
          ),
        ],
      ),
    );
  }
}
