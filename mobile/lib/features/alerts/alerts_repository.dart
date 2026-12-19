import '../../core/api_client.dart';
import '../../core/errors.dart';
import 'models/alert.dart';
import 'models/ward.dart';

/// What the Active Alerts screen needs: the alerts plus ward names to label them.
class ActiveAlertsData {
  const ActiveAlertsData({required this.alerts, required this.wards});

  final List<Alert> alerts;
  final Map<int, Ward> wards; // may be empty if ward names could not be loaded
}

/// Gets alert data from the API. The screen talks to this, never to HTTP directly,
/// which also lets tests swap in fake data.
class AlertsRepository {
  AlertsRepository(this._api);

  final ApiClient _api;

  /// Alerts in effect now. With [wardIds], only alerts for those wards; null means all wards.
  ///
  /// The API filters by one ward at a time (`?ward=<id>`), so for several wards we ask
  /// once per ward, all at the same time, then merge. An alert covering two of the
  /// wards comes back twice, so duplicates are removed by id.
  Future<ActiveAlertsData> fetchActiveAlerts({List<int>? wardIds}) async {
    // Start all requests at once.
    final wardsFuture = fetchWardNames();
    final lists = await Future.wait([
      if (wardIds == null)
        _fetchAlertList('/api/alerts/active/')
      else
        for (final id in wardIds) _fetchAlertList('/api/alerts/active/?ward=$id'),
    ]);

    final byId = <int, Alert>{
      for (final list in lists)
        for (final alert in list) alert.id: alert,
    };
    // Newest first, like the server's own order.
    final epoch = DateTime.fromMillisecondsSinceEpoch(0);
    final alerts = byId.values.toList()
      ..sort((a, b) => (b.publishedAt ?? epoch).compareTo(a.publishedAt ?? epoch));
    return ActiveAlertsData(alerts: alerts, wards: await wardsFuture);
  }

  Future<List<Alert>> _fetchAlertList(String path) async {
    final json = await _api.getJson(path);
    if (json is! List) {
      throw const DataFormatException('expected a list of alerts');
    }
    return [
      for (final item in json)
        if (item is Map<String, dynamic>)
          Alert.fromJson(item)
        else
          throw const DataFormatException('alert is not a JSON object'),
    ];
  }

  /// One alert by id (`GET /api/alerts/<id>/`), e.g. after tapping a notification.
  /// A cancelled alert is no longer public: the server answers 404 (ServerException).
  Future<Alert> fetchAlert(int id) async {
    final json = await _api.getJson('/api/alerts/$id/');
    if (json is! Map<String, dynamic>) {
      throw const DataFormatException('alert is not a JSON object');
    }
    return Alert.fromJson(json);
  }

  /// All wards, for the setup screen. Throws AppException if they cannot be loaded.
  Future<List<Ward>> fetchWards() async {
    final json = await _api.getJson('/api/wards/');
    try {
      final features = (json as Map<String, dynamic>)['features'] as List;
      return [
        for (final feature in features) Ward.fromGeoJsonFeature(feature as Map<String, dynamic>),
      ];
    } on TypeError catch (e) {
      throw DataFormatException('bad wards JSON: $e');
    }
  }

  /// Ward names by id, for labelling alerts. Nice to have: if they fail to load, cards
  /// show "Ward #1" instead and the alerts are still displayed.
  Future<Map<int, Ward>> fetchWardNames() async {
    try {
      return {for (final ward in await fetchWards()) ward.id: ward};
    } on AppException {
      return {};
    }
  }
}
