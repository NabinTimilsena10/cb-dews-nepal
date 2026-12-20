import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../offline/offline_content.dart';
import 'safety_strings.dart';

/// The line at the top of the Safety, Contacts and Centres screens (and in the risk card)
/// that says how fresh the content is: "Saved on (date)", or, with no connection, "No connection. Showing the copy
/// saved on (date)." Amber when the user should know the content may be out of date.
class SavedStatus extends StatelessWidget {
  const SavedStatus({super.key, required this.content, required this.strings, this.keyPrefix = 'offline'});

  final SavedCopy content;
  final SafetyStrings strings;

  /// Start of the test keys, e.g. 'offline' -> Key('offline.status').
  final String keyPrefix;

  @override
  Widget build(BuildContext context) {
    final savedAt = content.savedAt;
    final error = content.lastError;
    final (String text, bool warn) = switch (content.origin) {
      ContentOrigin.none when content.refreshing => (strings.updating, false),
      ContentOrigin.none => (strings.notDownloaded, true),
      ContentOrigin.builtIn => (strings.builtIn, true),
      _ when savedAt == null => (strings.notDownloaded, true),
      ContentOrigin.saved when error is NetworkException => (strings.offlineSavedOn(savedAt), true),
      ContentOrigin.saved when error != null => (strings.notUpdatedSavedOn(savedAt), true),
      _ => (strings.savedOn(savedAt), false),
    };
    final colors = Theme.of(context).colorScheme;
    return Semantics(
      liveRegion: true,
      child: Container(
        key: Key('$keyPrefix.status'),
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
        color: warn ? Colors.amber.shade100 : colors.surfaceContainerHighest,
        child: Row(
          children: [
            Icon(
              warn ? Icons.cloud_off : Icons.offline_pin_outlined,
              size: 20,
              color: warn ? Colors.brown.shade800 : colors.onSurfaceVariant,
            ),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                text,
                key: Key('$keyPrefix.statusText'),
                style: TextStyle(color: warn ? Colors.brown.shade900 : colors.onSurfaceVariant),
              ),
            ),
            if (content.refreshing)
              const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2))
            else if (warn)
              IconButton(
                key: Key('$keyPrefix.retry'),
                tooltip: strings.updating,
                icon: const Icon(Icons.refresh),
                onPressed: content.refresh,
              ),
          ],
        ),
      ),
    );
  }
}
