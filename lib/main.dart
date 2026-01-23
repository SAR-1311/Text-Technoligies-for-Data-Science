import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'firebase_options.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(
    options: DefaultFirebaseOptions.currentPlatform,
  );
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Flutter Demo',
      theme: ThemeData(
        primarySwatch: Colors.blue,
      ),
      home: const MyHomePage(title: 'Flutter + Firebase Functions'),
    );
  }
}

class MyHomePage extends StatefulWidget {
  const MyHomePage({super.key, required this.title});
  final String title;

  @override
  State<MyHomePage> createState() => _MyHomePageState();
}

class _MyHomePageState extends State<MyHomePage> {
  String _response = 'Press the button to call the function.';

  Future<void> _callFunction() async {
    try {
      final function = FirebaseFunctions.instanceFor(region: "europewest")
      .httpsCallable('get_dreams');
      final result = await function.call();
      setState(() {
        _response = result.data['message'];
      });
    } on FirebaseFunctionsException catch (e) {
      print('Caught firebase functions exception: ${e.code} ${e.message}');
      setState(() {
        _response = 'Error: ${e.message}';
      });
    } catch (e) {
      print('Caught generic exception: $e');
      setState(() {
        _response = 'Error: $e';
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.title),
      ),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: <Widget>[
            Text(
              _response,
            ),
          ],
        ),
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: _callFunction,
        tooltip: 'Call Function',
        child: const Icon(Icons.cloud_upload),
      ),
    );
  }
}
