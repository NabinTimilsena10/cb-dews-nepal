import 'dart:async';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'core/api_client.dart';
import 'core/config.dart';
import 'core/phone_actions.dart';
import 'features/alerts/alerts_repository.dart';
import 'features/auth/auth_session.dart';
import 'features/auth/token_store.dart';
import 'features/offline/offline_content.dart';
import 'features/offline/offline_store.dart';
import 'features/push/device_registration.dart';
import 'features/push/push_service.dart';
import 'features/reports/device_inputs.dart';
import 'features/reports/outbox.dart';
import 'features/reports/outbox_sender.dart';
import 'features/reports/photo_processor.dart';
import 'features/reports/reporting_services.dart';
import 'features/reports/reports_repository.dart';
import 'features/risk/current_risk.dart';
import 'features/risk/risk_store.dart';
import 'features/settings/server_settings.dart';
import 'features/settings/settings_store.dart';

/// Builds the whole app: settings, login, outbox, offline safety content, push. main.dart
/// uses the real phone inputs; the on-phone integration tests pass a fake [location],
/// [photos] and [phone] (so no real call or SMS is started), [simulateReports] so their
/// reports are labelled SIMULATED, and [includeTestWards] so they can use the hidden TEST
/// wards (Demo Ward A/B) like e2e_check does.
Future<Widget> buildApp({
  LocationProvider? location,
  PhotoSource? photos,
  PhoneActions? phone,
  bool simulateReports = false,
  bool includeTestWards = false,
}) async {
  AppConfig.checkForRelease();
  final prefs = await SharedPreferences.getInstance();
  final settings = SettingsStore(prefs);
  // The server chosen in Settings > Advanced, if this build accepts it; otherwise the default.
  final policy = AppConfig.serverPolicy;
  final api = ApiClient(
    baseUrl: ServerSettings.startAddress(settings, policy, AppConfig.apiBaseUrl),
    includeTestWards: includeTestWards,
  );
  final server = ServerSettings(
    api: api,
    store: settings,
    policy: policy,
    defaultAddress: AppConfig.apiBaseUrl,
    isLanDemo: AppConfig.isLanDemo,
  );

  final auth = AuthSession(api, TokenStore(FlutterSecureStore(), prefs));
  await auth.restore(); // notices a login lost after a reinstall or restore
  final repository = ReportsRepository(api, auth);
  final sender = OutboxSender(
    outbox: await Outbox.open(),
    submitReport: repository.submit,
    currentUserId: () => auth.user?.id,
    onlineEvents: _backOnline(),
  );
  final reporting = ReportingServices(
    auth: auth,
    repository: repository,
    sender: sender,
    location: location ?? GeolocatorLocationProvider(),
    photos: photos ?? ImagePickerPhotoSource(),
    processor: PhotoProcessor(NativeImageCodec()),
    simulateReports: simulateReports,
  );

  // Firebase reads android/app/google-services.json (added at build time).
  // If it fails, the app still works and shows alerts; only push is missing.
  PushService? push;
  try {
    await Firebase.initializeApp();
    push = PushService(DeviceRegistrar(api, settings), auth: auth);
    await push.init();
  } catch (e) {
    debugPrint('Push notifications are not available: $e');
    push = null;
  }

  // Safety guidelines, emergency numbers and evacuation centres: shows the copy saved on
  // the phone at once, then downloads a new one in the background.
  final content = OfflineContent(api: api, store: await OfflineStore.open());
  unawaited(content.start());

  // The current risk level for the card on the Alerts tab: saved copy first, then download.
  final risk = CurrentRisk(api: api, store: await RiskStore.open());
  unawaited(risk.start());

  unawaited(sender.start()); // send reports left in the outbox, then keep retrying
  return CbDewsApp(
    alertsRepository: AlertsRepository(api),
    settingsStore: settings,
    push: push,
    reporting: reporting,
    content: content,
    phone: phone,
    location: reporting.location,
    server: server,
    risk: risk,
  );
}

/// Fires each time the phone gets a network connection (Wi-Fi or mobile data) again.
Stream<void> _backOnline() => Connectivity()
    .onConnectivityChanged
    .where((results) => results.any((r) => r != ConnectivityResult.none))
    .map((_) {});
