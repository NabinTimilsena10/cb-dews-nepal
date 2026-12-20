import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart' show appFlavor;

import 'server_address.dart';

/// App settings that are fixed when the app is built.
///
/// Set the default API address with:  flutter run --dart-define=API_BASE_URL=https://example.org
/// Default: http://localhost:8000 (works on a USB phone after "adb reverse tcp:8000 tcp:8000").
/// The user can choose another server in Settings > Advanced (see server_address.dart).
class AppConfig {
  AppConfig._();

  static const String apiBaseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );

  /// True in the "LAN demo" build (flutter build apk --flavor lanDemo): the laptop-over-Wi-Fi
  /// demo, which may use plain http:// to a local network address. Settings shows a label.
  static bool get isLanDemo => appFlavor == 'lanDemo';

  /// Which server addresses this build accepts (see ServerAddressPolicy).
  static ServerAddressPolicy get serverPolicy => ServerAddressPolicy.forBuild(
        isLanDemo: isLanDemo,
        isRelease: kReleaseMode,
      );

  /// Release builds must talk to the server over HTTPS only (except the LAN demo build).
  /// Android blocks plain HTTP in release too (network_security_config.xml);
  /// this check gives a clear message instead of a confusing network error.
  static void checkForRelease() {
    if (kReleaseMode && !isLanDemo && !apiBaseUrl.startsWith('https://')) {
      throw StateError(
        'Release builds need an https:// API_BASE_URL, got "$apiBaseUrl".',
      );
    }
  }
}
