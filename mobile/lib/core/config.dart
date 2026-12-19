import 'package:flutter/foundation.dart';

/// App settings that are fixed when the app is built.
///
/// Set the API address with:  flutter run --dart-define=API_BASE_URL=https://example.org
/// Default: http://localhost:8000 (works on a USB phone after "adb reverse tcp:8000 tcp:8000").
class AppConfig {
  AppConfig._();

  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );

  /// Release builds must talk to the server over HTTPS only.
  /// Android blocks plain HTTP in release too (network_security_config.xml);
  /// this check gives a clear message instead of a confusing network error.
  static void checkForRelease() {
    if (kReleaseMode && !apiBaseUrl.startsWith('https://')) {
      throw StateError(
        'Release builds need an https:// API_BASE_URL, got "$apiBaseUrl".',
      );
    }
  }
}
