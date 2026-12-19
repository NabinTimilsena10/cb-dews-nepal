import 'package:material_ui/material_ui.dart';

import '../../../core/language.dart';
import '../../../theme/severity_style.dart';
import '../alert_labels.dart';
import '../models/alert.dart';

/// Coloured pill with icon + text, e.g. [⚠ Moderate]. Never colour alone.
class SeverityBadge extends StatelessWidget {
  const SeverityBadge({super.key, required this.severity, required this.language});

  final Severity severity;
  final AppLanguage language;

  @override
  Widget build(BuildContext context) {
    final style = SeverityStyle.of(severity);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: style.background,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(style.icon, size: 18, color: style.foreground),
          const SizedBox(width: 4),
          Text(
            severityLabel(severity, language),
            style: TextStyle(color: style.foreground, fontWeight: FontWeight.bold),
          ),
        ],
      ),
    );
  }
}
