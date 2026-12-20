import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../../core/language.dart';
import '../../theme/severity_style.dart';
import '../alerts/alert_labels.dart';
import '../alerts/models/alert.dart' show Hazard, Severity, SourceType;
import '../alerts/widgets/severity_badge.dart';
import '../alerts/widgets/source_badge.dart';
import '../safety/safety_strings.dart';
import '../safety/saved_status.dart';
import 'current_risk.dart';
import 'risk_models.dart';
import 'risk_strings.dart';

/// The card at the top of the Alerts tab: the risk level now in each of the user's wards.
///
/// For each ward: a coloured bar with the ward's overall level, then one row for flood and
/// one for landslide. Every level has colour + icon + text. UNKNOWN is grey with a "?" and
/// is explained as "does not mean it is safe"; a level older than [riskStaleAfter] is shown
/// as UNKNOWN with "Last known: ...". Below: when the weather data was last downloaded,
/// and the "Saved on ..." line of the copy kept on the phone.
class RiskCard extends StatefulWidget {
  const RiskCard({
    super.key,
    required this.risk,
    required this.language,
    required this.wardIds,
    this.clock = DateTime.now,
  });

  final CurrentRisk risk;
  final AppLanguage language;
  final List<int> wardIds;
  final DateTime Function() clock;

  @override
  State<RiskCard> createState() => _RiskCardState();
}

class _RiskCardState extends State<RiskCard> {
  late final Timer _tick;

  @override
  void initState() {
    super.initState();
    // Redraw every minute, so a level turns UNKNOWN when it becomes too old even if
    // nothing new is downloaded (e.g. no connection).
    _tick = Timer.periodic(const Duration(minutes: 1), (_) => setState(() {}));
  }

  @override
  void dispose() {
    _tick.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final strings = RiskStrings(widget.language);
    final theme = Theme.of(context);
    return ListenableBuilder(
      listenable: widget.risk,
      builder: (context, _) {
        final data = widget.risk.data;
        final now = widget.clock();
        final wards = [
          if (data != null)
            for (final id in widget.wardIds) (id: id, rows: data.forWard(id)),
        ];
        final anyUnknown = data == null ||
            wards.any((w) => w.rows.any((r) => r.levelAt(now) == Severity.unknown));

        return Card(
          key: const Key('risk.card'),
          margin: const EdgeInsets.only(bottom: 12),
          clipBehavior: Clip.antiAlias,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
                child: Row(
                  children: [
                    Icon(Icons.speed, color: theme.colorScheme.primary),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(strings.title, style: theme.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold)),
                    ),
                  ],
                ),
              ),
              if (data == null)
                _NoData(refreshing: widget.risk.refreshing, strings: strings, onRetry: widget.risk.refresh)
              else ...[
                for (final ward in wards)
                  _WardRisk(
                    wardId: ward.id,
                    name: _wardName(data, ward.id),
                    rows: ward.rows,
                    now: now,
                    language: widget.language,
                    strings: strings,
                  ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 4, 12, 0),
                  child: Text(
                    data.lastUpdated == null ? strings.noWeatherData : strings.weatherUpdated(data.lastUpdated!),
                    key: const Key('risk.lastUpdated'),
                    style: theme.textTheme.bodySmall,
                  ),
                ),
              ],
              if (anyUnknown)
                Padding(
                  padding: const EdgeInsets.fromLTRB(12, 6, 12, 0),
                  child: Text(
                    strings.unknownMeaning,
                    key: const Key('risk.unknownMeaning'),
                    style: theme.textTheme.bodySmall?.copyWith(fontWeight: FontWeight.bold),
                  ),
                ),
              Padding(
                padding: const EdgeInsets.fromLTRB(12, 6, 12, 8),
                child: Text(strings.note, style: theme.textTheme.bodySmall),
              ),
              if (data != null)
                SavedStatus(content: widget.risk, strings: SafetyStrings(widget.language), keyPrefix: 'risk'),
            ],
          ),
        );
      },
    );
  }

  String _wardName(CurrentRiskData data, int id) {
    final name = data.wardName(id);
    if (name == null) return AppStrings(widget.language).wardFallback(id);
    return widget.language == AppLanguage.ne ? name.ne : name.en;
  }
}

/// Nothing downloaded yet and nothing saved on the phone.
class _NoData extends StatelessWidget {
  const _NoData({required this.refreshing, required this.strings, required this.onRetry});

  final bool refreshing;
  final RiskStrings strings;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    if (refreshing) {
      return Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2)),
            const SizedBox(width: 12),
            Expanded(child: Text(strings.loading)),
          ],
        ),
      );
    }
    final style = SeverityStyle.of(Severity.unknown);
    return Container(
      key: const Key('risk.noData'),
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
      padding: const EdgeInsets.all(8),
      color: style.background,
      child: Row(
        children: [
          Icon(style.icon, color: style.foreground),
          const SizedBox(width: 8),
          Expanded(child: Text(strings.notAvailable, style: TextStyle(color: style.foreground))),
          IconButton(
            key: const Key('risk.retry'),
            onPressed: onRetry,
            icon: Icon(Icons.refresh, color: style.foreground),
          ),
        ],
      ),
    );
  }
}

/// One ward: the coloured bar with its overall level, then flood and landslide.
class _WardRisk extends StatelessWidget {
  const _WardRisk({
    required this.wardId,
    required this.name,
    required this.rows,
    required this.now,
    required this.language,
    required this.strings,
  });

  final int wardId;
  final String name;
  final List<HazardRisk> rows;
  final DateTime now;
  final AppLanguage language;
  final RiskStrings strings;

  @override
  Widget build(BuildContext context) {
    final overall = overallLevel([for (final r in rows) r.levelAt(now)]);
    final style = SeverityStyle.of(overall);
    return Padding(
      key: Key('risk.ward.$wardId'),
      padding: const EdgeInsets.fromLTRB(12, 4, 12, 4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(
            label: '$name: ${severityLabel(overall, language)}',
            excludeSemantics: true,
            child: Container(
              key: Key('risk.ward.$wardId.overall.${overall.name}'),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              decoration: BoxDecoration(color: style.background, borderRadius: BorderRadius.circular(8)),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      name,
                      style: TextStyle(color: style.foreground, fontWeight: FontWeight.bold, fontSize: 16),
                    ),
                  ),
                  Icon(style.icon, color: style.foreground),
                  const SizedBox(width: 6),
                  Text(
                    severityLabel(overall, language),
                    style: TextStyle(color: style.foreground, fontWeight: FontWeight.bold, fontSize: 16),
                  ),
                ],
              ),
            ),
          ),
          for (final row in rows) _HazardRow(row: row, now: now, language: language, strings: strings),
        ],
      ),
    );
  }
}

class _HazardRow extends StatelessWidget {
  const _HazardRow({required this.row, required this.now, required this.language, required this.strings});

  final HazardRisk row;
  final DateTime now;
  final AppLanguage language;
  final RiskStrings strings;

  @override
  Widget build(BuildContext context) {
    final level = row.levelAt(now);
    final stale = row.isStale(now);
    final assessedAt = row.assessedAt;
    return Padding(
      key: Key('risk.ward.${row.wardId}.${row.hazard.name}.${level.name}'),
      padding: const EdgeInsets.only(top: 6, left: 4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(row.hazard == Hazard.flood ? Icons.flood : Icons.landslide, size: 20),
              const SizedBox(width: 8),
              Expanded(child: Text(hazardLabel(row.hazard, language))),
              if (row.simulated && !stale) ...[
                _DemoChip(language: language),
                const SizedBox(width: 6),
              ],
              SeverityBadge(severity: level, language: language),
            ],
          ),
          if (stale)
            Padding(
              padding: const EdgeInsets.only(left: 28, top: 2),
              child: Text(
                assessedAt == null ? '' : strings.lastKnown(row.level, assessedAt),
                key: Key('risk.ward.${row.wardId}.${row.hazard.name}.lastKnown'),
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ),
        ],
      ),
    );
  }
}

/// SIMULATED rainfall caused this level: never mistaken for real data (decision D4).
class _DemoChip extends StatelessWidget {
  const _DemoChip({required this.language});

  final AppLanguage language;

  @override
  Widget build(BuildContext context) {
    return Container(
      key: const Key('risk.demo'),
      padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
      decoration: BoxDecoration(color: SourceBadge.simulatedColor, borderRadius: BorderRadius.circular(4)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.science, color: Colors.white, size: 14),
          const SizedBox(width: 3),
          Text(
            sourceLabel(SourceType.simulated, language),
            style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold),
          ),
        ],
      ),
    );
  }
}
