import 'package:flutter/foundation.dart';

import '../../core/api_client.dart';
import '../../core/errors.dart';
import '../../core/single_flight.dart';
import '../offline/offline_content.dart';
import 'risk_models.dart';
import 'risk_store.dart';

/// The current risk levels for the risk card on the Alerts tab.
///
/// On [start]: show the copy saved on the phone straight away, then download a new one.
/// [refresh] downloads again (with the alerts list: pull to refresh, app back in the
/// foreground, a push arrived). A failed download keeps what is on screen; the card then
/// says "No connection, saved on (date)". Works like OfflineContent.
class CurrentRisk extends ChangeNotifier implements SavedCopy {
  CurrentRisk({required this._api, required this._store, DateTime Function()? clock}) : _clock = clock ?? DateTime.now;

  static const path = '/api/risk/current/';

  final ApiClient _api;
  final RiskStore _store;
  final DateTime Function() _clock;
  final _singleFlight = SingleFlight<String>();

  CurrentRiskData? _data;
  DateTime? _savedAt;
  ContentOrigin _origin = ContentOrigin.none;
  AppException? _lastError;
  bool _refreshing = false;

  /// What to show, or null before anything was loaded.
  CurrentRiskData? get data => _data;
  @override
  DateTime? get savedAt => _savedAt;
  @override
  ContentOrigin get origin => _origin;
  @override
  AppException? get lastError => _lastError;
  @override
  bool get refreshing => _refreshing;

  /// Show the saved copy, then download a new one.
  Future<void> start() async {
    final saved = await _store.load();
    // A download that finished first is newer: keep it.
    if (saved != null && _origin == ContentOrigin.none) _show(saved.data, saved.savedAt, ContentOrigin.saved);
    await refresh();
  }

  /// Download and save. Several calls at once share one download.
  @override
  Future<void> refresh() => _singleFlight.run('risk', _download);

  Future<void> _download() async {
    _refreshing = true;
    notifyListeners();
    try {
      final json = await _api.getJson(path);
      final data = CurrentRiskData.fromJson(json); // checked before it replaces anything
      final now = _clock();
      await _store.save(json, now);
      _lastError = null;
      _show(data, now, ContentOrigin.fresh);
    } on AppException catch (e) {
      _lastError = e;
      debugPrint('Current risk not downloaded: $e');
    } finally {
      _refreshing = false;
      notifyListeners();
    }
  }

  void _show(CurrentRiskData data, DateTime savedAt, ContentOrigin origin) {
    _data = data;
    _savedAt = savedAt;
    _origin = origin;
    notifyListeners();
  }
}
