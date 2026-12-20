import 'dart:convert';
import 'dart:io';

import 'package:path_provider/path_provider.dart';

import 'offline_bundle.dart';

/// The last downloaded bundle and when it was saved on this phone.
class SavedBundle {
  const SavedBundle(this.bundle, this.savedAt);
  final OfflineBundle bundle;
  final DateTime savedAt;
}

/// Keeps the offline bundle in one file in the app's private folder, so it survives
/// restarts and is there when the phone has no connection:
///
/// ```text
/// (app files)/offline_bundle.json   {"saved_at": "...", "bundle": {...server JSON...}}
/// ```
///
/// The file is written to a temporary file first and then renamed, so it is always either
/// the old complete copy or the new complete copy, never half of one.
class OfflineStore {
  OfflineStore(this.file);

  final File file;

  static Future<OfflineStore> open() async =>
      OfflineStore(File('${(await getApplicationSupportDirectory()).path}/offline_bundle.json'));

  /// Save the server's JSON exactly as received ([json] must already have been checked
  /// with OfflineBundle.fromJson).
  Future<void> save(Object? json, DateTime savedAt) async {
    await file.parent.create(recursive: true);
    final temp = File('${file.path}.tmp');
    await temp.writeAsString(jsonEncode({'saved_at': savedAt.toUtc().toIso8601String(), 'bundle': json}), flush: true);
    await temp.rename(file.path);
  }

  /// The saved copy, or null if there is none or it cannot be read.
  Future<SavedBundle?> load() async {
    try {
      if (!await file.exists()) return null;
      final saved = jsonDecode(await file.readAsString()) as Map<String, dynamic>;
      return SavedBundle(
        OfflineBundle.fromJson(saved['bundle']),
        DateTime.parse(saved['saved_at'] as String),
      );
    } on Object {
      return null; // damaged: the app downloads a new copy and overwrites it
    }
  }
}
