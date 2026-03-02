import 'dart:async';

import 'package:Dreamscape/widgets/dream_form.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

Widget _dialogHost({
  required Future<void> Function(String) onSubmit,
  String title = 'Add New Dream',
  String submitLabel = 'Add Dream',
}) {
  return MaterialApp(
    home: Scaffold(
      body: Builder(
        builder: (context) {
          return Center(
            child: ElevatedButton(
              onPressed: () {
                showDialog<void>(
                  context: context,
                  builder: (_) => DreamForm(
                    title: title,
                    submitLabel: submitLabel,
                    onSubmit: onSubmit,
                  ),
                );
              },
              child: const Text('Open'),
            ),
          );
        },
      ),
    ),
  );
}

Future<void> _openForm(WidgetTester tester) async {
  await tester.tap(find.text('Open'));
  await tester.pumpAndSettle();
}

void main() {
  group('DreamForm', () {
    testWidgets('form renders with title and submit label', (tester) async {
      await tester.pumpWidget(
        _dialogHost(
          onSubmit: (_) async {},
          title: 'Add New Dream',
          submitLabel: 'Add Dream',
        ),
      );

      await _openForm(tester);

      expect(find.text('Add New Dream'), findsOneWidget);
      expect(find.text('Add Dream'), findsOneWidget);
    });

    testWidgets('empty text shows validation error', (tester) async {
      await tester.pumpWidget(_dialogHost(onSubmit: (_) async {}));

      await _openForm(tester);
      await tester.tap(find.text('Add Dream'));
      await tester.pump();

      expect(find.text('Please enter your dream'), findsOneWidget);
    });

    testWidgets('submit button triggers callback', (tester) async {
      String? submitted;

      await tester.pumpWidget(
        _dialogHost(
          onSubmit: (text) async {
            submitted = text;
          },
        ),
      );

      await _openForm(tester);
      await tester.enterText(
        find.byType(TextField),
        'I was flying over mountains',
      );
      await tester.tap(find.text('Add Dream'));
      await tester.pumpAndSettle();

      expect(submitted, 'I was flying over mountains');
    });

    testWidgets('loading state shows spinner during submit', (tester) async {
      final completer = Completer<void>();

      await tester.pumpWidget(_dialogHost(onSubmit: (_) => completer.future));

      await _openForm(tester);
      await tester.enterText(find.byType(TextField), 'Long running submit');
      await tester.tap(find.text('Add Dream'));
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);

      completer.complete();
      await tester.pumpAndSettle();
    });

    testWidgets('cancel button closes dialog', (tester) async {
      await tester.pumpWidget(_dialogHost(onSubmit: (_) async {}));

      await _openForm(tester);
      expect(find.text('Add New Dream'), findsOneWidget);

      await tester.tap(find.text('Cancel'));
      await tester.pumpAndSettle();

      expect(find.text('Add New Dream'), findsNothing);
    });
  });
}
