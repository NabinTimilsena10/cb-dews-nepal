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

  Future<ActiveAlertsData> fetchActiveAlerts() async {
    // Start both requests at once.
    final alertsFuture = _api.getJson('/api/alerts/active/');
    final wardsFuture = fetchWardNames();

    final json = await alertsFuture;
    if (json is! List) {
      throw const DataFormatException('expected a list of alerts');
    }
    final alerts = [
      for (final item in json)
        if (item is Map<String, dynamic>)
          Alert.fromJson(item)
        else
          throw const DataFormatException('alert is not a JSON object'),
    ];
    return ActiveAlertsData(alerts: alerts, wards: await wardsFuture);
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
