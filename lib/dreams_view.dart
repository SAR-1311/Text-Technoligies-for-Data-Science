import 'package:flutter/material.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'dream.dart';

class DreamsView extends StatefulWidget {
  const DreamsView({super.key});

  @override
  State<DreamsView> createState() => _DreamsViewState();
}

class _DreamsViewState extends State<DreamsView> {
  bool _isLoading = false;
  List<Dream> _dreams = [];

  Future<void> _getDreams() async {
    if (_isLoading) {
      return;
    }

    setState(() {
      _isLoading = true;
    });

    try {
      final HttpsCallable callable = FirebaseFunctions.instanceFor(
        region: 'europe-west4',
      ).httpsCallable('get_dreams');
      final result = await callable.call();
      final dreamsData = List<Map<String, dynamic>>.from(result.data['dreams']);
      setState(() {
        _dreams = dreamsData.map((data) => Dream.fromMap(data)).toList();
      });
    } catch (e) {
      print(e);
    } finally {
      setState(() {
        _isLoading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Dream Analysis')),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : _dreams.isEmpty
          ? Center(
              child: ElevatedButton(
                onPressed: _getDreams,
                child: const Text('Get Dreams'),
              ),
            )
          : ListView.builder(
              itemCount: _dreams.length,
              itemBuilder: (context, index) {
                final dream = _dreams[index];
                return Card(
                  margin: const EdgeInsets.all(8.0),
                  child: Padding(
                    padding: const EdgeInsets.all(16.0),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          dream.title,
                          style: Theme.of(context).textTheme.headlineLarge,
                        ),
                        const SizedBox(height: 8.0),
                        Text(dream.selftext),
                        const SizedBox(height: 16.0),
                        Text(
                          'Analysis:',
                          style: Theme.of(context).textTheme.headlineMedium,
                        ),
                        const SizedBox(height: 8.0),
                        Text(dream.analysis),
                      ],
                    ),
                  ),
                );
              },
            ),
    );
  }
}
