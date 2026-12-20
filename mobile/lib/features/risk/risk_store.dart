import 'dart:convert';
import 'dart:io';

import 'package:path_provider/path_provider.dart';

import 'risk_models.dart';

/// The last downloaded risk levels and when they were saved on this phone.
class SavedRisk {
  const SavedRisk(this.data, this.savedAt);
  final CurrentRiskData data;
  final DateTime savedAt;
}

/// Keeps the last answer of /api/risk/current/ in one file in the app's private folder,
/// so the risk card still shows something (with "Saved on ...") when there is no connection.
/// Same idea as OfflineStore:
///
/// ```text
/// (app files)/risk_current.json   {"saved_at": "...", "risk": {...server JSON...}}
/// ```
///
/// Written to a temporary file first and then renamed, so it is never half written.
/// All pilot wards are saved, so changing wards offline still shows their saved levels.
class RiskStore {
  RiskStore(this.file);

  final File file;

  static Future<RiskStore> open() async =>
      RiskStore(File('${(await getApplicationSupportDirectory()).path}/risk_current.json'));

  /// Save the server's JSON as received ([json] must already have been checked with
  /// CurrentRiskData.fromJson).
  Future<void> save(Object? json, DateTime savedAt) async {
    await file.parent.create(recursive: true);
    final temp = File('${file.path}.tmp');
    await temp.writeAsString(jsonEncode({'saved_at': savedAt.toUtc().toIso8601String(), 'risk': json}), flush: true);
    await temp.rename(file.path);
  }

  /// The saved copy, or null if there is none or it cannot be read.
  Future<SavedRisk?> load() async {
    try {
      if (!await file.exists()) return null;
      final saved = jsonDecode(await file.readAsString()) as Map<String, dynamic>;
      return SavedRisk(CurrentRiskData.fromJson(saved['risk']), DateTime.parse(saved['saved_at'] as String));
    } on Object {
      return null; // damaged: the next download overwrites it
    }
  }
}
