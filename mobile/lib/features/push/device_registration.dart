import 'dart:convert';

import '../../core/api_client.dart';
import '../settings/settings_store.dart';

/// What the server is told about this phone (POST /api/devices/register/).
class DeviceRegistration {
  const DeviceRegistration({required this.fid, required this.settings, this.platform = 'ANDROID'});

  /// Firebase Installation ID: the address FCM uses to reach this app installation.
  final String fid;
  final UserSettings settings;
  final String platform;

  Map<String, Object> toJson() => {
        'push_id': fid,
        'push_id_type': 'FID',
        'platform': platform,
        'language': settings.language.name, // "ne" or "en"
        'ward_ids': [...settings.wardIds]..sort(),
      };

  /// The same text for the same registration, used to notice when anything changed.
  String get fingerprint => jsonEncode(toJson());
}

/// Tells the server about this phone, but only when needed: when the FID, the wards
/// or the language changed, or once a day (so the server's "last seen" stays fresh and
/// a device the server switched off is switched back on).
class DeviceRegistrar {
  DeviceRegistrar(this._api, this._store, {DateTime Function()? clock, this.refreshAfter = const Duration(days: 1)})
      : _clock = clock ?? DateTime.now;

  final ApiClient _api;
  final SettingsStore _store;
  final DateTime Function() _clock;
  final Duration refreshAfter;

  /// Registers if needed. Returns true if it contacted the server. Throws an
  /// AppException if the server cannot be reached; then nothing is saved, so the next
  /// call (next app start or settings change) tries again.
  Future<bool> sync(DeviceRegistration registration) async {
    final now = _clock();
    final lastAt = _store.lastRegisteredAt;
    final unchanged = _store.lastRegistration == registration.fingerprint;
    final fresh = lastAt != null && now.difference(lastAt) < refreshAfter;
    if (unchanged && fresh) return false;

    await _api.postJson('/api/devices/register/', registration.toJson());
    await _store.saveLastRegistration(registration.fingerprint, now);
    return true;
  }

  /// Tells the server to stop sending to this FID (e.g. Firebase unregistered it).
  Future<void> unregister(String fid) async {
    await _store.clearLastRegistration();
    await _api.postJson('/api/devices/unregister/', {'push_id': fid});
  }
}

/// Reads the alert id from a notification's data ("alert_id": "12"). Null if missing or bad.
int? parseAlertId(Object? value) => switch (value) {
      int id => id,
      String text => int.tryParse(text),
      _ => null,
    };
