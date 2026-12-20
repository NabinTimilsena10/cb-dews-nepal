import 'dart:convert';

import '../../core/api_client.dart';
import '../settings/settings_store.dart';

/// What the server is told about this phone (POST /api/devices/register/).
class DeviceRegistration {
  const DeviceRegistration({required this.fid, required this.settings, this.platform = 'ANDROID', this.userId});

  /// Firebase Installation ID: the address FCM uses to reach this app installation.
  final String fid;
  final UserSettings settings;
  final String platform;

  /// The logged-in account, or null. The server links the phone to the account that sends
  /// the login token with the registration, so the reporter's own report updates reach it.
  final int? userId;

  Map<String, Object> toJson() => {
        'push_id': fid,
        'push_id_type': 'FID',
        'platform': platform,
        'language': settings.language.name, // "ne" or "en"
        'ward_ids': [...settings.wardIds]..sort(),
      };

  /// The same text for the same registration, used to notice when anything changed
  /// (including logging in to another account).
  String get fingerprint => jsonEncode({...toJson(), 'user': userId});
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
  Future<bool> sync(DeviceRegistration registration, {String? accessToken}) async {
    final now = _clock();
    final lastAt = _store.lastRegisteredAt;
    final unchanged = _store.lastRegistration == registration.fingerprint;
    final fresh = lastAt != null && now.difference(lastAt) < refreshAfter;
    if (unchanged && fresh) return false;

    await _api.postJson('/api/devices/register/', registration.toJson(), accessToken: accessToken);
    await _store.saveLastRegistration(registration.fingerprint, now);
    return true;
  }

  /// On logout: the phone keeps its alerts but is no longer linked to the account, so it
  /// stops getting that account's report updates. The next sync registers it again
  /// without an account.
  Future<void> unlink(String fid, String accessToken) async {
    await _api.postJson('/api/devices/unlink/', {'push_id': fid}, accessToken: accessToken);
    await _store.clearLastRegistration();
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

/// What a tapped notification should open.
sealed class PushTarget {
  const PushTarget(this.id);
  final int id;

  /// Kept with a notification the app shows itself ("alert:12" / "report:5").
  String get payload;

  /// From an FCM message's data. Alerts: {"alert_id": "12", ...}.
  /// Report updates: {"type": "report_status", "report_id": "5", "status": "VERIFIED"}.
  static PushTarget? fromData(Map<String, dynamic> data) {
    if (data['type'] == 'report_status') {
      final id = parseAlertId(data['report_id']);
      return id == null ? null : ReportTarget(id);
    }
    final id = parseAlertId(data['alert_id']);
    return id == null ? null : AlertTarget(id);
  }

  /// From our own notification's payload. A bare number is an alert (older app versions).
  static PushTarget? fromPayload(String? payload) {
    if (payload == null) return null;
    if (payload.startsWith('report:')) {
      final id = int.tryParse(payload.substring(7));
      return id == null ? null : ReportTarget(id);
    }
    final id = int.tryParse(payload.startsWith('alert:') ? payload.substring(6) : payload);
    return id == null ? null : AlertTarget(id);
  }

  @override
  bool operator ==(Object other) => other is PushTarget && other.runtimeType == runtimeType && other.id == id;

  @override
  int get hashCode => Object.hash(runtimeType, id);
}

class AlertTarget extends PushTarget {
  const AlertTarget(super.id);
  @override
  String get payload => 'alert:$id';
}

class ReportTarget extends PushTarget {
  const ReportTarget(super.id);
  @override
  String get payload => 'report:$id';
}
