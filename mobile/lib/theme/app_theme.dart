import 'package:material_ui/material_ui.dart';

/// The CB-DEWS look: Material 3, a calm blue base colour (severity colours are kept
/// for alerts only), and the bundled Noto Sans Devanagari font so Nepali renders offline.
class AppTheme {
  AppTheme._();

  static const Color brandBlue = Color(0xFF0D47A1);
  static const String fontFamily = 'NotoSansDevanagari';

  static ThemeData light() {
    final scheme = ColorScheme.fromSeed(seedColor: brandBlue);
    return ThemeData(
      colorScheme: scheme,
      fontFamily: fontFamily,
      appBarTheme: AppBarTheme(
        backgroundColor: scheme.primary,
        foregroundColor: scheme.onPrimary,
      ),
    );
  }
}
