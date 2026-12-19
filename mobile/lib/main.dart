import 'package:firebase_core/firebase_core.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'core/api_client.dart';
import 'core/config.dart';
import 'features/alerts/alerts_repository.dart';
import 'features/push/device_registration.dart';
import 'features/push/push_service.dart';
import 'features/settings/settings_store.dart';

/// Entry point: check the config, open settings, set up push, start the app.
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  AppConfig.checkForRelease();
  final api = ApiClient(baseUrl: AppConfig.apiBaseUrl);
  final settings = await SettingsStore.open();

  // Firebase reads android/app/google-services.json (added at build time).
  // If it fails, the app still works and shows alerts; only push is missing.
  PushService? push;
  try {
    await Firebase.initializeApp();
    push = PushService(DeviceRegistrar(api, settings));
    await push.init();
  } catch (e) {
    debugPrint('Push notifications are not available: $e');
    push = null;
  }

  runApp(CbDewsApp(alertsRepository: AlertsRepository(api), settingsStore: settings, push: push));
}
