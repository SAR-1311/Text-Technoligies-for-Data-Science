import 'package:Dreamscape/theme/colors.dart';
import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:google_fonts/google_fonts.dart';
import 'firebase_options.dart';
import 'pages/dreamscape_search.dart';
import 'pages/dreams_management.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Dreamscape',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF4285F4)),
        textTheme: GoogleFonts.robotoTextTheme(),
      ),
      home: const DreamscapeHome(),
    );
  }
}

class DreamscapeHome extends StatefulWidget {
  const DreamscapeHome({super.key});

  @override
  State<DreamscapeHome> createState() => _DreamscapeHomeState();
}

class _DreamscapeHomeState extends State<DreamscapeHome> {
  int _selectedIndex = 0;

  final List<Widget> _pages = const [
    DreamscapeSearch(),
    DreamsManagement(),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: _pages[_selectedIndex],
      bottomNavigationBar: NavigationBar(
        backgroundColor: DreamscapeColors.glassLight,
        selectedIndex: _selectedIndex,
        onDestinationSelected: (index) {
          setState(() {
            _selectedIndex = index;
          });
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.search),
            selectedIcon: Icon(Icons.search, color: Color(0xFF4285F4)),
            label: 'Search',
          ),
          NavigationDestination(
            icon: Icon(Icons.nights_stay_outlined),
            selectedIcon: Icon(Icons.nights_stay, color: Color(0xFF4285F4)),
            label: 'Dreams',
          ),
        ],
      ),
    );
  }
}
