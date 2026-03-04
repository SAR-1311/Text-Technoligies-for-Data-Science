import 'package:Dreamscape/utils/dream_links.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('buildDreamUrl returns canonical share link', () {
    expect(
      buildDreamUrl('2cwr2w'),
      'https://dreamscape-f5bcc.web.app/dream/2cwr2w',
    );
  });
}
