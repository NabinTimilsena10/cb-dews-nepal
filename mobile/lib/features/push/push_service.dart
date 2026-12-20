import 'dart:async';

import 'package:firebase_app_installations/firebase_app_installations.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../../core/errors.dart';
import '../auth/auth_session.dart';
import '../settings/settings_store.dart';
import 'device_registration.dart';

/// The Android notification channel for alerts. The id must match the backend
/// (ANDROID_CHANNEL_ID in backend/apps/notifications/fcm.py) and AndroidManifest.xml.
const alertsChannel = AndroidNotificationChannel(
  'disaster_alerts',
  'Disaster alerts',
  description: 'Flood and landslide warnings for your wards',
  importance: Importance.max, // sound, and pops up on screen
);

/// Updates about the user's own hazard reports (verified, not accepted...). A normal
/// notification: it must never sound like a disaster alert. Id = REPORT_CHANNEL_ID in fcm.py.
const reportsChannel = AndroidNotificationChannel(
  'report_updates',
  'My report updates',
  description: 'When the authority has checked a hazard report you sent',
  importance: Importance.defaultImportance,
);

/// Everything to do with push notifications: Firebase registration, showing notifications
/// while the app is open, and opening an alert or report when a notification is tapped.
/// The decisions (when to register, what to send) are in device_registration.dart.
class PushService {
  PushService(this._registrar, {this.auth});

  final DeviceRegistrar _registrar;

  /// When someone is logged in, the registration carries their login, which links this
  /// phone to their account (for their report updates). Null: never linked.
  final AuthSession? auth;

  final _messaging = FirebaseMessaging.instance;
  final _local = FlutterLocalNotificationsPlugin();

  /// Called with an alert id when the user taps an alert notification.
  void Function(int alertId)? onOpenAlert;

  /// Called with a report id when the user taps a report update.
  void Function(int reportId)? onOpenReport;

  /// Called when an alert push arrives while the app is open (e.g. to refresh the list).
  void Function()? onAlertReceived;

  /// Called when a report update arrives while the app is open (refresh My reports).
  void Function()? onReportUpdate;

  String? _fid;
  UserSettings? _settings;

  /// Set up channels and listeners. Call once, at app start.
  Future<void> init() async {
    await _local.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      ),
      // Tapped a notification we showed while the app was open.
      onDidReceiveNotificationResponse: (response) => _open(PushTarget.fromPayload(response.payload)),
    );
    final android = _local.resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
    await android?.createNotificationChannel(alertsChannel);
    await android?.createNotificationChannel(reportsChannel);

    // App open: Android does not show FCM notifications itself, so we do.
    FirebaseMessaging.onMessage.listen(_showWhileOpen);
    // App in the background: Android showed the notification; it was tapped.
    FirebaseMessaging.onMessageOpenedApp.listen((m) => _open(PushTarget.fromData(m.data)));
    // Firebase gave this installation a (new) FID, or took it away.
    _messaging.onRegistered.listen(_useFid);
    _messaging.onUnregistered.listen(_forgetFid);
  }

  /// If the app was started by tapping a notification, what it should open.
  Future<PushTarget?> launchTarget() async {
    final message = await _messaging.getInitialMessage(); // app was closed
    if (message != null) return PushTarget.fromData(message.data);
    final details = await _local.getNotificationAppLaunchDetails(); // our own notification
    if (details?.didNotificationLaunchApp ?? false) {
      return PushTarget.fromPayload(details!.notificationResponse?.payload);
    }
    return null;
  }

  /// Ask Android 13+ for permission to show notifications. Returns true if allowed.
  Future<bool> requestPermission() async {
    final result = await _messaging.requestPermission();
    return result.authorizationStatus == AuthorizationStatus.authorized;
  }

  /// Register this phone for the chosen wards and language. Call at start and again
  /// whenever the settings change; it only contacts the server when something changed.
  Future<void> start(UserSettings settings) async {
    _settings = settings;
    if (_fid == null) {
      try {
        await _messaging.register(); // finishes when FCM has registered this installation
        _fid = await FirebaseInstallations.instance.getId(); // the same FID onRegistered gives
      } catch (e) {
        // E.g. no network or no Google Play services. Alerts still show in the app.
        debugPrint('Push registration with Firebase failed: $e');
        return;
      }
    }
    await _sync();
  }

  /// Register again if needed, e.g. after logging in (to link the phone to the account).
  Future<void> resync() => _sync();

  /// Before logging out: unlink this phone from the account. Errors are only logged;
  /// the logout goes ahead.
  Future<void> unlinkAccount(String accessToken) async {
    final fid = _fid;
    if (fid == null) return;
    try {
      await _registrar.unlink(fid, accessToken);
    } on AppException catch (e) {
      debugPrint('Could not unlink the device from the account: $e');
    }
  }

  void _useFid(String fid) {
    _fid = fid;
    _sync();
  }

  Future<void> _forgetFid(String fid) async {
    if (_fid == fid) _fid = null;
    try {
      await _registrar.unregister(fid);
    } on AppException catch (e) {
      debugPrint('Could not unregister device: $e');
    }
  }

  Future<void> _sync() async {
    final fid = _fid;
    final settings = _settings;
    if (fid == null || settings == null) return;
    final user = auth?.user;
    String? token;
    if (user != null) {
      try {
        token = await auth!.accessToken();
      } on AppException catch (e) {
        debugPrint('No login token for the device registration ($e); registering without the account.');
      }
    }
    try {
      final registration = DeviceRegistration(fid: fid, settings: settings, userId: token == null ? null : user?.id);
      final sent = await _registrar.sync(registration, accessToken: token);
      if (sent) debugPrint('Device registered for wards ${settings.wardIds}${token == null ? '' : ' (linked to account)'}');
    } on AppException catch (e) {
      // Not saved as registered, so the next start or settings change tries again.
      debugPrint('Device registration failed: $e');
    }
  }

  Future<void> _showWhileOpen(RemoteMessage message) async {
    final target = PushTarget.fromData(message.data);
    final isReport = target is ReportTarget;
    if (isReport) {
      onReportUpdate?.call();
    } else {
      onAlertReceived?.call(); // an alert was published, changed or cancelled: reload the list
    }
    final notification = message.notification;
    if (notification == null) return;
    final channel = isReport ? reportsChannel : alertsChannel;
    await _local.show(
      // One notification per alert / report. Report ids are offset so they never replace an alert.
      id: target == null ? message.hashCode : (isReport ? 1000000000 + target.id : target.id),
      title: notification.title,
      body: notification.body,
      notificationDetails: NotificationDetails(
        android: AndroidNotificationDetails(
          channel.id,
          channel.name,
          channelDescription: channel.description,
          importance: channel.importance,
          priority: isReport ? Priority.defaultPriority : Priority.high,
        ),
      ),
      payload: target?.payload,
    );
  }

  void _open(PushTarget? target) {
    switch (target) {
      case AlertTarget(:final id):
        onOpenAlert?.call(id);
      case ReportTarget(:final id):
        onOpenReport?.call(id);
      case null:
        break;
    }
  }
}
