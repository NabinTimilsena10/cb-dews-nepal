// Made-up risk answers for the tests. Not real data.
import 'dart:io';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/features/risk/current_risk.dart';
import 'package:cb_dews_nepal/features/risk/risk_models.dart';
import 'package:cb_dews_nepal/features/risk/risk_store.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

/// One row of /api/risk/current/.
Map<String, Object?> riskRow({
  int ward = 1,
  String hazard = 'FLOOD',
  String level = 'LOW',
  DateTime? assessedAt,
  String? dataSource = 'MODELLED',
}) =>
    {
      'ward': ward,
      'ward_name_en': ward == 1 ? 'Demo Ward A' : 'Demo Ward B',
      'ward_name_ne': ward == 1 ? 'डेमो वडा A' : 'डेमो वडा B',
      'hazard': hazard,
      'level': level,
      'assessed_at': assessedAt?.toUtc().toIso8601String(),
      'data_source': level == 'UNKNOWN' && assessedAt == null ? null : dataSource,
      'data_until': null,
      'metrics': <String, Object>{},
      'triggered_by': <Object>[],
    };

/// The whole answer: [rows], and the last weather download at [lastUpdated].
Map<String, Object?> riskJson(List<Map<String, Object?>> rows, {DateTime? lastUpdated}) => {
      'last_updated': lastUpdated?.toUtc().toIso8601String(),
      'note': 'Automatic prototype assessment...',
      'results': rows,
    };

/// A RiskStore kept in memory (widget tests cannot wait for real files).
class MemoryRiskStore extends RiskStore {
  MemoryRiskStore() : super(File('unused'));
  Object? json;
  DateTime? savedAt;

  @override
  Future<void> save(Object? json, DateTime savedAt) async {
    this.json = json;
    this.savedAt = savedAt;
  }

  @override
  Future<SavedRisk?> load() async => json == null ? null : SavedRisk(CurrentRiskData.fromJson(json), savedAt!);
}

ApiClient apiWith(Future<http.Response> Function(http.Request) handler) =>
    ApiClient(baseUrl: 'http://localhost:8000', httpClient: MockClient(handler));

CurrentRisk riskWith(ApiClient api, RiskStore store, {DateTime Function()? clock}) =>
    CurrentRisk(api: api, store: store, clock: clock);
