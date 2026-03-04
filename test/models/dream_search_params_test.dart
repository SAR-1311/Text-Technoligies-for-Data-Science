import 'package:Dreamscape/models/dream_search_params.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('DreamSearchParams', () {
    test('defaults are correct', () {
      final params = DreamSearchParams.defaults();

      expect(params.mode, 'indexed');
      expect(params.topK, 20);
      expect(params.lengthMinChars, 0);
      expect(params.lengthMaxChars, isNull);
      expect(params.alpha, 0.8);
      expect(params.lexK, 50);
      expect(params.vecK, 50);
      expect(params.nsfwFilter, 'all');
    });

    test('toMap includes required keys', () {
      final params = DreamSearchParams.defaults();
      final map = params.toMap();

      expect(map['mode'], 'indexed');
      expect(map['top_k'], 20);
      expect(map['length_min_chars'], 0);
      expect(map['alpha'], 0.8);
      expect(map['lex_k'], 50);
      expect(map['vec_k'], 50);
      expect(map['nsfw_filter'], 'all');
      expect(map.containsKey('length_max_chars'), isFalse);
    });

    test('toMap includes length_max_chars when present', () {
      final params = DreamSearchParams.defaults().copyWith(lengthMaxChars: 640);
      final map = params.toMap();

      expect(map['length_max_chars'], 640);
    });

    test('copyWith replaces individual fields', () {
      final params = DreamSearchParams.defaults().copyWith(
        mode: 'hybrid',
        topK: 8,
        lengthMinChars: 20,
        lengthMaxChars: 300,
        alpha: 0.3,
        lexK: 70,
        vecK: 30,
        nsfwFilter: 'sfw_only',
      );

      expect(params.mode, 'hybrid');
      expect(params.topK, 8);
      expect(params.lengthMinChars, 20);
      expect(params.lengthMaxChars, 300);
      expect(params.alpha, 0.3);
      expect(params.lexK, 70);
      expect(params.vecK, 30);
      expect(params.nsfwFilter, 'sfw_only');
    });

    test('copyWith can clear max bound explicitly', () {
      final withMax = DreamSearchParams.defaults().copyWith(
        lengthMaxChars: 500,
      );
      final withoutMax = withMax.copyWith(clearLengthMax: true);

      expect(withMax.lengthMaxChars, 500);
      expect(withoutMax.lengthMaxChars, isNull);
    });
  });
}
