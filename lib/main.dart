import 'package:Dreamscape/theme/colors.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_web_plugins/url_strategy.dart';
import 'package:google_fonts/google_fonts.dart';

import 'firebase_options.dart';
import 'pages/dream_detail_page.dart';
import 'pages/dreamscape_search.dart';
import 'pages/dreams_management.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  if (kIsWeb) {
    setUrlStrategy(PathUrlStrategy());
  }

  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  Route<dynamic> _onGenerateRoute(RouteSettings settings) {
    final routeName = settings.name ?? '/';
    final uri = Uri.tryParse(routeName);
    final segments = uri?.pathSegments ?? const <String>[];

    if (segments.length == 2 && segments.first == 'dream') {
      final dreamId = segments[1].trim();
      final args = settings.arguments is DreamDetailPageArgs
          ? settings.arguments as DreamDetailPageArgs
          : null;

      return MaterialPageRoute(
        settings: settings,
        builder: (_) => DreamDetailPage(
          dreamId: dreamId,
          initialText: args?.initialText,
          initialTitle: args?.initialTitle,
          initialNsfw: args?.initialNsfw,
        ),
      );
    }

    return MaterialPageRoute(
      settings: settings,
      builder: (_) => const DreamscapeHome(),
    );
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Dreamscape',
      debugShowCheckedModeBanner: false,
      onGenerateRoute: _onGenerateRoute,
      theme: ThemeData(
        useMaterial3: true,
        brightness: Brightness.dark,
        colorScheme: const ColorScheme.dark(
          primary: DreamscapeColors.pinkOrchid,
          secondary: DreamscapeColors.lilac,
          surface: DreamscapeColors.surfaceDark,
          secondaryContainer:
              DreamscapeColors.surfaceMedium, // fixes nav indicator
          onPrimary: DreamscapeColors.background,
          onSecondary: DreamscapeColors.background,
          onSurface: DreamscapeColors.textPrimary,
        ),
        scaffoldBackgroundColor: DreamscapeColors.background,
        textTheme: GoogleFonts.interTextTheme(),
        iconButtonTheme: IconButtonThemeData(
          style: ButtonStyle(
            overlayColor: WidgetStateProperty.resolveWith((states) {
              if (states.contains(WidgetState.hovered)) {
                return DreamscapeColors.lilac.withValues(alpha: 0.22);
              }
              if (states.contains(WidgetState.pressed)) {
                return DreamscapeColors.lilac.withValues(alpha: 0.30);
              }
              return null;
            }),
          ),
        ),
        textButtonTheme: TextButtonThemeData(
          style: ButtonStyle(
            overlayColor: WidgetStateProperty.resolveWith((states) {
              if (states.contains(WidgetState.hovered)) {
                return DreamscapeColors.pinkOrchid.withValues(alpha: 0.16);
              }
              if (states.contains(WidgetState.pressed)) {
                return DreamscapeColors.pinkOrchid.withValues(alpha: 0.24);
              }
              return null;
            }),
          ),
        ),
        filledButtonTheme: FilledButtonThemeData(
          style: ButtonStyle(
            overlayColor: WidgetStateProperty.resolveWith((states) {
              if (states.contains(WidgetState.hovered)) {
                return Colors.white.withValues(alpha: 0.16);
              }
              if (states.contains(WidgetState.pressed)) {
                return Colors.white.withValues(alpha: 0.24);
              }
              return null;
            }),
          ),
        ),
      ),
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

  final List<Widget> _pages = const [DreamscapeSearch(), DreamsManagement()];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: _pages[_selectedIndex],
      bottomNavigationBar: NavigationBar(
        backgroundColor: DreamscapeColors.glassLight,
        indicatorColor: Colors.transparent, // removes the background
        selectedIndex: _selectedIndex,
        onDestinationSelected: (index) {
          setState(() {
            _selectedIndex = index;
          });
        },
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.search),
            selectedIcon: Icon(
              Icons.search,
              color: DreamscapeColors.pinkOrchid,
            ),
            label: 'Search',
          ),
          NavigationDestination(
            icon: Icon(Icons.nights_stay_outlined),
            selectedIcon: Icon(
              Icons.nights_stay,
              color: DreamscapeColors.pinkOrchid,
            ),
            label: 'Dreams',
          ),
        ],
      ),
    );
  }
}
