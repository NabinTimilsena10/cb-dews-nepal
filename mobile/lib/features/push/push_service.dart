import 'dart:async';

import 'package:firebase_app_installations/firebase_app_installations.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../../core/errors.dart';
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

/// Everything to do with push notifications: Firebase registration, showing alerts
/// while the app is open, and opening an alert when a notification is tapped.
/// The decisions (when to register, what to send) are in device_registration.dart.
class PushService {
  PushService(this._registrar);

  final DeviceRegistrar _registrar;
  final _messaging = FirebaseMessaging.instance;
  final _local = FlutterLocalNotificationsPlugin();

  /// Called with an alert id when the user taps an alert notification.
  void Function(int alertId)? onOpenAlert;

  /// Called when a push message arrives while the app is open (e.g. to refresh the list).
  void Function()? onAlertReceived;

  String? _fid;
  UserSettings? _settings;

  /// Set up channels and listeners. Call once, at app start.
  Future<void> init() async {
    await _local.initialize(
      settings: const InitializationSettings(
        android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      ),
      // Tapped a notification we showed while the app was open.
      onDidReceiveNotificationResponse: (response) => _open(parseAlertId(response.payload)),
    );
    await _local
        .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>()
        ?.createNotificationChannel(alertsChannel);

    // App open: Android does not show FCM notifications itself, so we do.
    FirebaseMessaging.onMessage.listen(_showWhileOpen);
    // App in the background: Android showed the notification; it was tapped.
    FirebaseMessaging.onMessageOpenedApp.listen((m) => _open(parseAlertId(m.data['alert_id'])));
    // Firebase gave this installation a (new) FID, or took it away.
    _messaging.onRegistered.listen(_useFid);
    _messaging.onUnregistered.listen(_forgetFid);
  }

  /// If the app was started by tapping an alert notification, that alert's id.
  Future<int?> launchAlertId() async {
    final message = await _messaging.getInitialMessage(); // app was closed
    if (message != null) return parseAlertId(message.data['alert_id']);
    final details = await _local.getNotificationAppLaunchDetails(); // our own notification
    if (details?.didNotificationLaunchApp ?? false) {
      return parseAlertId(details!.notificationResponse?.payload);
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
    try {
      final sent = await _registrar.sync(DeviceRegistration(fid: fid, settings: settings));
      if (sent) debugPrint('Device registered for wards ${settings.wardIds}');
    } on AppException catch (e) {
      // Not saved as registered, so the next start or settings change tries again.
      debugPrint('Device registration failed: $e');
    }
  }

  Future<void> _showWhileOpen(RemoteMessage message) async {
    onAlertReceived?.call(); // an alert was published, changed or cancelled: reload the list
    final notification = message.notification;
    if (notification == null) return;
    final alertId = parseAlertId(message.data['alert_id']);
    await _local.show(
      id: alertId ?? message.hashCode, // one notification per alert
      title: notification.title,
      body: notification.body,
      notificationDetails: NotificationDetails(
        android: AndroidNotificationDetails(
          alertsChannel.id,
          alertsChannel.name,
          channelDescription: alertsChannel.description,
          importance: Importance.max,
          priority: Priority.high,
        ),
      ),
      payload: alertId?.toString(),
    );
  }

  void _open(int? alertId) {
    if (alertId != null) onOpenAlert?.call(alertId);
  }
}
