import 'package:material_ui/material_ui.dart';

import '../../../core/language.dart';
import '../../../core/nepal_time.dart';
import '../../../theme/severity_style.dart';
import '../alert_labels.dart';
import '../models/alert.dart';
import '../models/ward.dart';
import 'severity_badge.dart';
import 'source_badge.dart';

/// One alert: severity, hazard, source, title, message, what to do, wards, expiry.
class AlertCard extends StatelessWidget {
  const AlertCard({
    super.key,
    required this.alert,
    required this.language,
    this.wards = const {},
  });

  final Alert alert;
  final AppLanguage language;
  final Map<int, Ward> wards;

  @override
  Widget build(BuildContext context) {
    final strings = AppStrings(language);
    final text = Theme.of(context).textTheme;
    final severityColor = SeverityStyle.of(alert.severity).background;
    final instructions = alert.instructions(language);
    final wardNames = alert.wardIds
        .map((id) => wards[id]?.name(language) ?? strings.wardFallback(id))
        .join(', ');

    return Card(
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: severityColor, width: 2),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (alert.isSimulated)
            SourceBadge(
              sourceType: alert.sourceType,
              sourceName: alert.sourceName,
              language: language,
            ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    SeverityBadge(severity: alert.severity, language: language),
                    _HazardChip(hazard: alert.hazard, language: language),
                  ],
                ),
                const SizedBox(height: 12),
                Text(
                  alert.title(language),
                  style: text.titleMedium?.copyWith(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 6),
                Text(alert.message(language), style: text.bodyMedium),
                if (instructions.trim().isNotEmpty) ...[
                  const SizedBox(height: 10),
                  Text(strings.whatToDo,
                      style: text.labelLarge?.copyWith(fontWeight: FontWeight.bold)),
                  Text(instructions, style: text.bodyMedium),
                ],
                const Divider(height: 24),
                _InfoRow(icon: Icons.place, text: '${strings.wards}: $wardNames'),
                const SizedBox(height: 4),
                _InfoRow(
                  icon: Icons.schedule,
                  text: '${strings.expires}: ${formatNepalTime(alert.expiresAt, language)}',
                ),
                if (!alert.isSimulated) ...[
                  const SizedBox(height: 8),
                  SourceBadge(
                    sourceType: alert.sourceType,
                    sourceName: alert.sourceName,
                    language: language,
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _HazardChip extends StatelessWidget {
  const _HazardChip({required this.hazard, required this.language});

  final Hazard hazard;
  final AppLanguage language;

  @override
  Widget build(BuildContext context) {
    final icon = switch (hazard) {
      Hazard.flood => Icons.flood,
      Hazard.landslide => Icons.landslide,
      Hazard.heavyRain => Icons.thunderstorm,
      Hazard.other => Icons.report,
    };
    return Chip(
      avatar: Icon(icon, size: 18),
      label: Text(hazardLabel(hazard, language)),
      visualDensity: VisualDensity.compact,
    );
  }
}

class _InfoRow extends StatelessWidget {
  const _InfoRow({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 18, color: Theme.of(context).colorScheme.onSurfaceVariant),
        const SizedBox(width: 6),
        Expanded(child: Text(text)),
      ],
    );
  }
}
