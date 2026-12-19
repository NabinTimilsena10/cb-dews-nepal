import '../../../core/errors.dart';
import '../../../core/language.dart';

/// Risk level. `unknown` keeps the app working if the server adds a new value later.
enum Severity { low, moderate, high, critical, unknown }

enum Hazard { flood, landslide, heavyRain, other }

/// Where the alert came from (decision D4). Always shown on the card.
enum SourceType { official, admin, autoThreshold, community, simulated, unknown }

/// One alert, as returned by GET /api/alerts/active/ (PublicAlertSerializer).
class Alert {
  const Alert({
    required this.id,
    required this.titleEn,
    required this.titleNe,
    required this.messageEn,
    required this.messageNe,
    required this.instructionsEn,
    required this.instructionsNe,
    required this.hazard,
    required this.severity,
    required this.sourceType,
    required this.sourceName,
    required this.wardIds,
    required this.publishedAt,
    required this.expiresAt,
  });

  final int id;
  final String titleEn;
  final String titleNe;
  final String messageEn;
  final String messageNe;
  final String instructionsEn;
  final String instructionsNe;
  final Hazard hazard;
  final Severity severity;
  final SourceType sourceType;
  final String sourceName;
  final List<int> wardIds;
  final DateTime? publishedAt;
  final DateTime expiresAt;

  bool get isSimulated => sourceType == SourceType.simulated;

  String title(AppLanguage l) => _pick(l, titleNe, titleEn);
  String message(AppLanguage l) => _pick(l, messageNe, messageEn);
  String instructions(AppLanguage l) => _pick(l, instructionsNe, instructionsEn);

  /// Uses the chosen language, falling back to the other one if that text is empty.
  static String _pick(AppLanguage l, String ne, String en) {
    final preferred = l == AppLanguage.ne ? ne : en;
    return preferred.trim().isNotEmpty ? preferred : (l == AppLanguage.ne ? en : ne);
  }

  /// Builds an Alert from one JSON object. Throws DataFormatException if a
  /// required field is missing or has the wrong type.
  factory Alert.fromJson(Map<String, dynamic> json) {
    try {
      return Alert(
        id: json['id'] as int,
        titleEn: json['title_en'] as String,
        titleNe: json['title_ne'] as String,
        messageEn: json['message_en'] as String,
        messageNe: json['message_ne'] as String,
        instructionsEn: (json['instructions_en'] as String?) ?? '',
        instructionsNe: (json['instructions_ne'] as String?) ?? '',
        hazard: _hazard(json['hazard'] as String),
        severity: _severity(json['severity'] as String),
        sourceType: _sourceType(json['source_type'] as String),
        sourceName: (json['source_name'] as String?) ?? '',
        wardIds: (json['wards'] as List).cast<int>().toList(),
        publishedAt: json['published_at'] == null
            ? null
            : DateTime.parse(json['published_at'] as String),
        expiresAt: DateTime.parse(json['expires_at'] as String),
      );
    } on TypeError catch (e) {
      // A field was missing (null) or the wrong type.
      throw DataFormatException('bad alert JSON: $e');
    } on FormatException catch (e) {
      throw DataFormatException('bad date in alert: ${e.message}');
    }
  }

  static Severity _severity(String v) => switch (v) {
        'LOW' => Severity.low,
        'MODERATE' => Severity.moderate,
        'HIGH' => Severity.high,
        'CRITICAL' => Severity.critical,
        _ => Severity.unknown,
      };

  static Hazard _hazard(String v) => switch (v) {
        'FLOOD' => Hazard.flood,
        'LANDSLIDE' => Hazard.landslide,
        'HEAVY_RAIN' => Hazard.heavyRain,
        _ => Hazard.other,
      };

  static SourceType _sourceType(String v) => switch (v) {
        'OFFICIAL' => SourceType.official,
        'ADMIN' => SourceType.admin,
        'AUTO_THRESHOLD' => SourceType.autoThreshold,
        'COMMUNITY' => SourceType.community,
        'SIMULATED' => SourceType.simulated,
        _ => SourceType.unknown,
      };
}
