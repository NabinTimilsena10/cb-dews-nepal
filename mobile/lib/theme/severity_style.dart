import 'package:material_ui/material_ui.dart';

import '../features/alerts/models/alert.dart';

/// Colour + icon for each severity. The colour is never shown alone: the badge
/// always adds the icon and a text label, for colour-blind users and bright sunlight.
/// Text colours are chosen for readable contrast on each background.
class SeverityStyle {
  const SeverityStyle({
    required this.background,
    required this.foreground,
    required this.icon,
  });

  final Color background;
  final Color foreground;
  final IconData icon;

  static SeverityStyle of(Severity severity) => switch (severity) {
        Severity.low => const SeverityStyle(
            background: Color(0xFF2E7D32), // green
            foreground: Colors.white,
            icon: Icons.info_outline,
          ),
        Severity.moderate => const SeverityStyle(
            background: Color(0xFFFFD600), // yellow
            foreground: Colors.black,
            icon: Icons.warning_amber,
          ),
        Severity.high => const SeverityStyle(
            background: Color(0xFFEF6C00), // orange
            foreground: Colors.black,
            icon: Icons.warning,
          ),
        Severity.critical => const SeverityStyle(
            background: Color(0xFFC62828), // red
            foreground: Colors.white,
            icon: Icons.dangerous,
          ),
        Severity.unknown => const SeverityStyle(
            background: Color(0xFF616161), // grey
            foreground: Colors.white,
            icon: Icons.help_outline,
          ),
      };
}
