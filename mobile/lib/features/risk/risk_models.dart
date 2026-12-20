import '../../core/errors.dart';
import '../alerts/models/alert.dart' show Hazard, Severity;

/// The risk engine runs every 15 minutes. An assessment older than this is not shown as
/// its level any more but as UNKNOWN ("we do not know the risk now"), so an old LOW never
/// looks safe: e.g. the phone has been offline for hours, or the server stopped assessing.
const riskStaleAfter = Duration(hours: 1);

/// The two hazards the risk engine assesses (decision D1), in the order they are shown.
const riskHazards = [Hazard.flood, Hazard.landslide];

/// The latest risk level for one ward and one hazard: one row of GET /api/risk/current/.
/// The levels have the same names as alert severities, so they reuse [Severity] and its
/// colours, icons and words.
class HazardRisk {
  const HazardRisk({
    required this.wardId,
    required this.hazard,
    required this.level,
    this.wardNameEn,
    this.wardNameNe,
    this.assessedAt,
    this.simulated = false,
  });

  final int wardId;
  final Hazard hazard;

  /// As the server sent it. Use [levelAt] to show it.
  final Severity level;
  final String? wardNameEn;
  final String? wardNameNe;

  /// When the engine assessed it. Null = never assessed (then the level is UNKNOWN).
  final DateTime? assessedAt;

  /// True when SIMULATED (demo) rainfall caused the level: shown as "DEMO – NOT REAL".
  final bool simulated;

  factory HazardRisk.fromJson(Map<String, dynamic> json) {
    try {
      final assessedAt = json['assessed_at'] as String?;
      return HazardRisk(
        wardId: json['ward'] as int,
        wardNameEn: json['ward_name_en'] as String?,
        wardNameNe: json['ward_name_ne'] as String?,
        hazard: switch (json['hazard'] as String) {
          'FLOOD' => Hazard.flood,
          'LANDSLIDE' => Hazard.landslide,
          _ => Hazard.other,
        },
        level: switch (json['level'] as String) {
          'LOW' => Severity.low,
          'MODERATE' => Severity.moderate,
          'HIGH' => Severity.high,
          'CRITICAL' => Severity.critical,
          _ => Severity.unknown, // "UNKNOWN", or a level this app version does not know
        },
        assessedAt: assessedAt == null ? null : DateTime.parse(assessedAt),
        simulated: json['data_source'] == 'SIMULATED',
      );
    } on TypeError catch (e) {
      throw DataFormatException('bad risk JSON: $e');
    } on FormatException catch (e) {
      throw DataFormatException('bad date in risk: ${e.message}');
    }
  }

  /// True when a known level is too old to trust at [now] (see [riskStaleAfter]).
  bool isStale(DateTime now) {
    if (level == Severity.unknown) return false;
    final at = assessedAt;
    return at == null || now.difference(at) > riskStaleAfter;
  }

  /// The level to show at [now]: UNKNOWN when it is too old.
  Severity levelAt(DateTime now) => isStale(now) ? Severity.unknown : level;
}

/// The whole answer of GET /api/risk/current/ (all pilot wards, both hazards).
class CurrentRiskData {
  const CurrentRiskData({required this.lastUpdated, required this.rows});

  /// When the server last downloaded weather data successfully. Null = never.
  final DateTime? lastUpdated;
  final List<HazardRisk> rows;

  factory CurrentRiskData.fromJson(Object? json) {
    try {
      final map = json as Map<String, dynamic>;
      final lastUpdated = map['last_updated'] as String?;
      return CurrentRiskData(
        lastUpdated: lastUpdated == null ? null : DateTime.parse(lastUpdated),
        rows: [for (final row in map['results'] as List) HazardRisk.fromJson(row as Map<String, dynamic>)],
      );
    } on TypeError catch (e) {
      throw DataFormatException('bad risk JSON: $e');
    } on FormatException catch (e) {
      throw DataFormatException('bad date in risk: ${e.message}');
    }
  }

  /// Flood and landslide for one ward, always both. A hazard the server did not send
  /// (e.g. the ward is not a pilot ward) is UNKNOWN.
  List<HazardRisk> forWard(int wardId) => [
        for (final hazard in riskHazards)
          rows.where((r) => r.wardId == wardId && r.hazard == hazard).firstOrNull ??
              HazardRisk(wardId: wardId, hazard: hazard, level: Severity.unknown),
      ];

  /// The ward's name from any of its rows, or null if the server sent none.
  ({String en, String ne})? wardName(int wardId) {
    final row = rows.where((r) => r.wardId == wardId && r.wardNameEn != null).firstOrNull;
    return row == null ? null : (en: row.wardNameEn!, ne: row.wardNameNe ?? row.wardNameEn!);
  }
}

/// The level of a whole ward from its hazard levels: the most serious one. But LOW only
/// when every hazard is known to be LOW: LOW + UNKNOWN is UNKNOWN, never "safe".
Severity overallLevel(Iterable<Severity> levels) {
  const rank = {
    Severity.low: 1,
    Severity.moderate: 2,
    Severity.high: 3,
    Severity.critical: 4,
  };
  final known = levels.where((l) => l != Severity.unknown).toList();
  if (known.isEmpty) return Severity.unknown;
  final worst = known.reduce((a, b) => rank[a]! >= rank[b]! ? a : b);
  if (worst == Severity.low && known.length < levels.length) return Severity.unknown;
  return worst;
}
