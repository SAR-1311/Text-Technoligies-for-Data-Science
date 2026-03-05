import 'package:Dreamscape/models/dream_search_params.dart';
import 'package:Dreamscape/models/search_result.dart';
import 'package:Dreamscape/services/dream_service.dart';
import 'package:flutter_test/flutter_test.dart';

class _Call {
  final String name;
  final Map<String, dynamic> data;

  _Call(this.name, this.data);
}

void main() {
  group('DreamService', () {
    late List<_Call> calls;
    late Future<Map<String, dynamic>> Function(String, Map<String, dynamic>)
    invoker;

    setUp(() {
      calls = [];
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return <String, dynamic>{};
      };
      DreamService.setTestCallableInvoker((name, data) => invoker(name, data));
    });

    tearDown(() {
      DreamService.setTestCallableInvoker(null);
    });

    test('search returns list of SearchResult', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {
          'results': [
            {'dream_id': 'd1', 'snippet': 'first', 'score': 0.9, 'nsfw': true},
            {
              'dream_id': 'd2',
              'snippet': 'second',
              'score': 0.7,
              'nsfw': false,
            },
          ],
          'batch_size': 2,
          'offset': 0,
          'next_offset': 2,
          'has_more': true,
        };
      };

      final params = DreamSearchParams.defaults().copyWith(batchSize: 2);
      final page = await DreamService.search('flying', params: params);
      final results = page.results;

      expect(calls.single.name, 'search');
      expect(calls.single.data['query'], 'flying');
      expect(calls.single.data['batch_size'], 2);
      expect(calls.single.data['mode'], 'rerank');
      expect(calls.single.data['length_min_chars'], 20);
      expect(calls.single.data['nsfw_filter'], 'all');
      expect(results, hasLength(2));
      expect(page.hasMore, isTrue);
      expect(page.nextOffset, 2);
      expect(results.first, isA<SearchResult>());
      expect(results.first.dreamId, 'd1');
      expect(results.first.isNsfw, isTrue);
    });

    test('search uses advanced params payload', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'results': []};
      };

      final params = DreamSearchParams.defaults().copyWith(
        mode: 'hybrid',
        batchSize: 33,
        lengthMinChars: 15,
        lengthMaxChars: 900,
        alpha: 0.25,
        lexK: 80,
        vecK: 44,
        nsfwFilter: 'sfw_only',
      );

      await DreamService.search('moon', params: params);

      final sent = calls.single.data;
      expect(sent['mode'], 'hybrid');
      expect(sent['batch_size'], 33);
      expect(sent['top_k'], 33);
      expect(sent['length_min_chars'], 15);
      expect(sent['length_max_chars'], 900);
      expect(sent['alpha'], 0.25);
      expect(sent['lex_k'], 80);
      expect(sent['vec_k'], 44);
      expect(sent['nsfw_filter'], 'sfw_only');
    });

    test('search handles empty results', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'results': []};
      };

      final page = await DreamService.search('none');
      expect(page.results, isEmpty);
    });

    test('search throws on error', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'error': 'Search failed'};
      };

      expect(() => DreamService.search('bad query'), throwsA(isA<Exception>()));
    });

    test('addDream returns success with dream_id', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'success': true, 'dream_id': 'abc-123'};
      };

      final result = await DreamService.addDream('test dream');

      expect(calls.single.name, 'add_dream');
      expect(calls.single.data['text'], 'test dream');
      expect(result['success'], true);
      expect(result['dream_id'], 'abc-123');
    });

    test('addDream propagates error payload', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'error': 'text is required'};
      };

      final result = await DreamService.addDream('');
      expect(result['error'], 'text is required');
    });

    test('deleteDream returns success', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'success': true};
      };

      final result = await DreamService.deleteDream('id-1');
      expect(calls.single.name, 'delete_dream');
      expect(calls.single.data['dream_id'], 'id-1');
      expect(result['success'], true);
    });

    test('getDream returns dream data', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'dream_id': 'id-2', 'text': 'dream body'};
      };

      final result = await DreamService.getDream('id-2');
      expect(calls.single.name, 'get_dream');
      expect(result['text'], 'dream body');
    });

    test('getDream returns dream nsfw metadata', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'dream_id': 'id-2', 'text': 'dream body', 'nsfw': true};
      };

      final result = await DreamService.getDream('id-2');
      expect(calls.single.name, 'get_dream');
      expect(result['nsfw'], true);
    });

    test('updateDream returns success', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'success': true, 'dream_id': 'id-3'};
      };

      final result = await DreamService.updateDream('id-3', 'updated');
      expect(calls.single.name, 'update_dream');
      expect(calls.single.data['dream_id'], 'id-3');
      expect(calls.single.data['text'], 'updated');
      expect(result['success'], true);
    });

    test('listDreams returns paginated results', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {
          'dreams': [
            {'dream_id': 'id-1', 'text': 'a'},
            {'dream_id': 'id-2', 'text': 'b'},
          ],
          'total': 42,
          'limit': 2,
          'offset': 0,
        };
      };

      final result = await DreamService.listDreams(limit: 2, offset: 0);
      expect(calls.single.name, 'list_dreams');
      expect(result['dreams'], hasLength(2));
      expect(result['total'], 42);
    });

    test('analyseDream returns analysis and disclaimer', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {
          'dream_id': 'id-4',
          'analysis': 'Sample analysis',
          'disclaimer': 'Not medical advice.',
        };
      };

      final result = await DreamService.analyseDream('id-4');
      expect(calls.single.name, 'analyse_dream');
      expect(calls.single.data['dream_id'], 'id-4');
      expect(result['analysis'], isNotEmpty);
      expect(result['disclaimer'], isNotEmpty);
    });

    test('analyseDream handles missing dream response', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'error': 'Dream not found.'};
      };

      final result = await DreamService.analyseDream('missing-id');
      expect(result['error'], 'Dream not found.');
    });

    test('getRandomDream returns dream data', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'dream_id': 'rand-1', 'text': 'random dream'};
      };

      final result = await DreamService.getRandomDream();
      expect(calls.single.name, 'random_dream');
      expect(result['dream_id'], 'rand-1');
    });

    test('getDreamCount returns integer count', () async {
      invoker = (name, data) async {
        calls.add(_Call(name, data));
        return {'count': 123};
      };

      final result = await DreamService.getDreamCount();
      expect(calls.single.name, 'get_dream_count');
      expect(result['count'], isA<int>());
      expect(result['count'], 123);
    });
  });
}
