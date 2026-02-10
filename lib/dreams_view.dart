// import 'package:flutter/material.dart';
// import 'package:cloud_functions/cloud_functions.dart';
// import 'dream.dart';
//
// class DreamsView extends StatefulWidget {
//   const DreamsView({super.key});
//
//   @override
//   State<DreamsView> createState() => _DreamsViewState();
// }
//
// class _DreamsViewState extends State<DreamsView> {
//   bool _isLoading = false;
//   List<Dream> _dreams = [];
//
//   @override
//   Widget build(BuildContext context) {
//     return Scaffold(
//       appBar: AppBar(title: const Text('Dream Analysis')),
//       body: _isLoading
//           ? const Center(child: CircularProgressIndicator())
//           : _dreams.isEmpty
//           ? Center(
//               child: ElevatedButton(
//                 onPressed: _getDreams,
//                 child: const Text('Get Dreams'),
//               ),
//             )
//           : ListView.builder(
//               itemCount: _dreams.length,
//               itemBuilder: (context, index) {
//                 final dream = _dreams[index];
//                 return Card(
//                   margin: const EdgeInsets.all(8.0),
//                   child: Padding(
//                     padding: const EdgeInsets.all(16.0),
//                     child: Column(
//                       crossAxisAlignment: CrossAxisAlignment.start,
//                       children: [
//                         Text(
//                           dream.title,
//                           style: Theme.of(context).textTheme.headlineLarge,
//                         ),
//                         const SizedBox(height: 8.0),
//                         Text(dream.selftext),
//                         const SizedBox(height: 16.0),
//                         Text(
//                           'Analysis:',
//                           style: Theme.of(context).textTheme.headlineMedium,
//                         ),
//                         const SizedBox(height: 8.0),
//                         Text(dream.analysis),
//                       ],
//                     ),
//                   ),
//                 );
//               },
//             ),
//     );
//   }
// }
//import 'package:flutter/material.dart';
//import '../services/dreams_service.dart';
//import '../models/dream.dart';
//Future<void> _showAnalysis(
//  BuildContext context,
//  String dreamId,
//) async {
  // Loading spinner
//  showDialog(
//   context: context,
//    barrierDismissible: false,
//    builder: (_) => const Center(child: CircularProgressIndicator()),
//  );

//  try {
//    final analysis = await DreamsService.analyseDream(dreamId);

//    Navigator.pop(context); // close loading

//    showDialog(
//      context: context,
//      builder: (_) => AlertDialog(
//        title: const Text("Dream Analysis"),
//        content: SingleChildScrollView(
//          child: Text(analysis),
//        ),
//        actions: [
//          TextButton(
//            onPressed: () => Navigator.pop(context),
//            child: const Text("Close"),
//          ),
//        ],
//      ),
//    );
//  } catch (e) {
//    Navigator.pop(context);

//    showDialog(
//      context: context,
//      builder: (_) => AlertDialog(
//        title: const Text("Error"),
//        content: Text(e.toString()),
//        actions: [
//          TextButton(
//            onPressed: () => Navigator.pop(context),
//            child: const Text("Close"),
//          ),
//        ],
//      ),
//    );
//  }
//}
//ListView.builder(
//  itemCount: dreams.length,
//  itemBuilder: (context, index) {
//    final Dream dream = dreams[index];
//Card(
//  margin: const EdgeInsets.all(8),
//  child: Padding(
//    padding: const EdgeInsets.all(12),
//    child: Column(
//      crossAxisAlignment: CrossAxisAlignment.start,
//      children: [
//        Text(
//          dream.title,
//          style: Theme.of(context).textTheme.titleMedium,
//        ),
//        const SizedBox(height: 6),
//        Text(
//          dream.text,
//          maxLines: 3,
//          overflow: TextOverflow.ellipsis,
//        ),
        // ✅ ADD THIS PART
//        const SizedBox(height: 12),
//        Align(
//          alignment: Alignment.centerRight,
//          child: ElevatedButton.icon(
//            icon: const Icon(Icons.psychology),
//            label: const Text("Psychoanalyse"),
//            onPressed: () =>
//                _showAnalysis(context, dream.id),
//          ),
//        ),
//      ],
//    ),
//  ),
//);
