import 'package:Dreamscape/models/search_result.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('SearchResult Model Tests', () {
    test('creates from map correctly', () {
      final map = {
        'dream_id': '550e8400-e29b-41d4-a716-446655440000',
        'score': 2.5,
        'snippet': 'I was flying over mountains...',
      };

      final result = SearchResult.fromMap(map);

      expect(result.dreamId, equals('550e8400-e29b-41d4-a716-446655440000'));
      expect(result.score, equals(2.5));
      expect(result.snippet, equals('I was flying over mountains...'));
    });

    test('handles zero score', () {
      final map = {
        'dream_id': 'uuid-123',
        'score': 0.0,
        'snippet': 'Test snippet',
      };

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(0.0));
    });

    test('handles negative score', () {
      final map = {
        'dream_id': 'uuid-123',
        'score': -1.0,
        'snippet': 'Test snippet',
      };

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(-1.0));
    });

    test('handles long snippet', () {
      final longSnippet = 'A' * 500;
      final map = {
        'dream_id': 'uuid-123',
        'score': 1.5,
        'snippet': longSnippet,
      };

      final result = SearchResult.fromMap(map);
      expect(result.snippet.length, equals(500));
    });

    test('handles empty snippet', () {
      final map = {
        'dream_id': 'uuid-123',
        'score': 1.0,
        'snippet': '',
      };

      final result = SearchResult.fromMap(map);
      expect(result.snippet, equals(''));
    });

    test('handles missing fields with defaults', () {
      final map = <String, dynamic>{};

      final result = SearchResult.fromMap(map);

      expect(result.dreamId, equals(''));
      expect(result.score, equals(0.0));
      expect(result.snippet, equals(''));
    });

    test('converts integer score to double', () {
      final map = {
        'dream_id': 'uuid-123',
        'score': 5, // Integer instead of double
        'snippet': 'Test',
      };

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(5.0));
      expect(result.score, isA<double>());
    });
  });
}
