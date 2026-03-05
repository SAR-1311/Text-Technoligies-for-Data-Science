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
      expect(result.isNsfw, isFalse);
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
      final map = {'dream_id': 'uuid-123', 'score': 1.0, 'snippet': ''};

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
      final map = {'dream_id': 'uuid-123', 'score': 5, 'snippet': 'Test'};

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(5.0));
      expect(result.score, isA<double>());
    });

    test('uses id key when dream_id is missing', () {
      final map = {
        'id': 'fallback-id',
        'score': 1.2,
        'snippet': 'Fallback id test',
      };

      final result = SearchResult.fromMap(map);
      expect(result.dreamId, equals('fallback-id'));
    });

    test('extracts dream id from url path', () {
      final map = {
        'url': 'https://dreamscape.app/dream/cf0db4a1',
        'score': 0.9,
        'snippet': 'URL extraction test',
      };

      final result = SearchResult.fromMap(map);
      expect(result.dreamId, equals('cf0db4a1'));
    });

    test('parses string score values', () {
      final map = {
        'dream_id': 'score-string-id',
        'score': '3.75',
        'snippet': 'String score test',
      };

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(3.75));
    });

    test('falls back to hybrid_score', () {
      final map = {
        'dream_id': 'hybrid-id',
        'hybrid_score': 0.42,
        'snippet': 'hybrid result',
      };

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(0.42));
    });

    test('falls back to similarity score', () {
      final map = {
        'dream_id': 'vector-id',
        'similarity': 0.88,
        'snippet': 'vector result',
      };

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(0.88));
    });

    test('parses nsfw boolean', () {
      final map = {
        'dream_id': 'nsfw-id',
        'score': 0.5,
        'snippet': 'nsfw snippet',
        'nsfw': true,
      };

      final result = SearchResult.fromMap(map);
      expect(result.isNsfw, isTrue);
    });

    test('parses optional score breakdown fields', () {
      final map = {
        'dream_id': 'score-breakdown-id',
        'score': 0.55,
        'lex_score': 7.25,
        'semantic_similarity': 0.73,
        'snippet': 'score breakdown',
      };

      final result = SearchResult.fromMap(map);
      expect(result.score, equals(0.55));
      expect(result.lexScore, equals(7.25));
      expect(result.semanticSimilarity, equals(0.73));
    });

    test('toMap preserves round-trip values', () {
      final original = SearchResult(
        dreamId: 'round-trip-id',
        score: 2.25,
        snippet: 'Round trip snippet',
        isNsfw: true,
      );

      final mapped = original.toMap();
      final reconstructed = SearchResult.fromMap(mapped);

      expect(reconstructed.dreamId, equals(original.dreamId));
      expect(reconstructed.score, equals(original.score));
      expect(reconstructed.snippet, equals(original.snippet));
      expect(reconstructed.isNsfw, equals(original.isNsfw));
    });
  });
}
