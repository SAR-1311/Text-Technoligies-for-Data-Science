import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter/material.dart';
import 'package:share_plus/share_plus.dart';

const String _dreamscapeBaseUrl = 'https://dreamscape-f5bcc.web.app';

String buildDreamUrl(String dreamId) {
  return '$_dreamscapeBaseUrl/dream/$dreamId';
}

Future<void> shareDreamLink(BuildContext context, String dreamId) async {
  final link = buildDreamUrl(dreamId);
  final shortId = dreamId.length <= 8 ? dreamId : dreamId.substring(0, 8);
  final message = 'Dream $shortId\n$link';

  try {
    await Share.share(message, subject: 'Dream $shortId');
  } catch (_) {
    await Clipboard.setData(ClipboardData(text: link));
    if (context.mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Share unavailable, link copied to clipboard'),
        ),
      );
    }
    return;
  }

  if (kIsWeb && context.mounted) {
    ScaffoldMessenger.of(
      context,
    ).showSnackBar(const SnackBar(content: Text('Share dialog opened')));
  }
}
