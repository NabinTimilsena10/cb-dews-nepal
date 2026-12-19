import 'package:material_ui/material_ui.dart';

import '../../../core/language.dart';
import '../alert_labels.dart';
import '../models/alert.dart';

/// Shows where an alert came from (decision D4).
/// SIMULATED alerts get a loud full-width banner so nobody mistakes them for a real warning.
class SourceBadge extends StatelessWidget {
  const SourceBadge({
    super.key,
    required this.sourceType,
    required this.sourceName,
    required this.language,
  });

  final SourceType sourceType;
  final String sourceName;
  final AppLanguage language;

  static const Color simulatedColor = Color(0xFF4A148C); // deep purple, unlike any severity colour

  @override
  Widget build(BuildContext context) {
    final label = sourceLabel(sourceType, language);

    if (sourceType == SourceType.simulated) {
      return Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        color: simulatedColor,
        child: Row(
          children: [
            const Icon(Icons.science, color: Colors.white, size: 20),
            const SizedBox(width: 8),
            Expanded(
              child: Text(
                label,
                style: const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.bold,
                  letterSpacing: 0.5,
                ),
              ),
            ),
          ],
        ),
      );
    }

    final strings = AppStrings(language);
    final scheme = Theme.of(context).colorScheme;
    final name = sourceName.trim();
    return Row(
      children: [
        Icon(_icon, size: 18, color: scheme.primary),
        const SizedBox(width: 6),
        Expanded(
          child: Text(
            '${strings.source}: $label${name.isEmpty ? '' : ' ($name)'}',
            style: TextStyle(color: scheme.onSurfaceVariant, fontWeight: FontWeight.w600),
          ),
        ),
      ],
    );
  }

  IconData get _icon => switch (sourceType) {
        SourceType.official => Icons.verified,
        SourceType.admin => Icons.admin_panel_settings,
        SourceType.autoThreshold => Icons.sensors,
        SourceType.community => Icons.groups,
        SourceType.simulated => Icons.science,
        SourceType.unknown => Icons.help_outline,
      };
}
