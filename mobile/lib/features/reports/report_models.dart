import '../../core/language.dart';

/// What the citizen saw. The API values match HazardReport.HazardType on the server.
enum ReportHazard {
  flood('FLOOD'),
  landslide('LANDSLIDE'),
  heavyRain('HEAVY_RAIN'),
  roadBlocked('ROAD_BLOCKED'),
  other('OTHER');

  const ReportHazard(this.apiValue);
  final String apiValue;

  static ReportHazard fromApi(Object? value) =>
      ReportHazard.values.firstWhere((h) => h.apiValue == value, orElse: () => ReportHazard.other);
}

/// Where a report is in the review. The API values match HazardReport.Status.
enum ReportStatus {
  submitted('SUBMITTED'),
  underReview('UNDER_REVIEW'),
  verified('VERIFIED'),
  rejected('REJECTED'),
  duplicate('DUPLICATE'),
  unknown('');

  const ReportStatus(this.apiValue);
  final String apiValue;

  static ReportStatus fromApi(Object? value) =>
      ReportStatus.values.firstWhere((s) => s.apiValue == value && s != unknown, orElse: () => ReportStatus.unknown);
}

/// One photo of a report, as the server lists it. The addresses need a login.
class ReportPhotoRef {
  const ReportPhotoRef({required this.id, required this.url, required this.thumbnailUrl});
  final int id;
  final String url;
  final String thumbnailUrl;

  factory ReportPhotoRef.fromJson(Map<String, dynamic> json) => ReportPhotoRef(
        id: json['id'] as int,
        url: json['url'] as String,
        thumbnailUrl: json['thumbnail_url'] as String,
      );
}

/// One of the user's own reports (GET /api/reports/mine/). Contains the staff's message to
/// the reporter, if any, but never the staff-only note.
class MyReport {
  const MyReport({
    required this.id,
    required this.hazard,
    required this.description,
    required this.latitude,
    required this.longitude,
    required this.status,
    required this.observedAt,
    required this.createdAt,
    this.wardNameEn,
    this.wardNameNe,
    this.inPilotArea = true,
    this.reporterMessage = '',
    this.reviewedAt,
    this.isSimulated = false,
    this.photos = const [],
  });

  final int id;
  final ReportHazard hazard;
  final String description;
  final double latitude;
  final double longitude;
  final ReportStatus status;
  final DateTime observedAt;
  final DateTime createdAt;
  final String? wardNameEn;
  final String? wardNameNe;
  final bool inPilotArea;
  final String reporterMessage;
  final DateTime? reviewedAt;
  final bool isSimulated;
  final List<ReportPhotoRef> photos;

  String? wardName(AppLanguage l) {
    final ne = wardNameNe;
    return l == AppLanguage.ne && ne != null && ne.trim().isNotEmpty ? ne : wardNameEn;
  }

  factory MyReport.fromJson(Map<String, dynamic> json) => MyReport(
        id: json['id'] as int,
        hazard: ReportHazard.fromApi(json['hazard_type']),
        description: (json['description'] as String?) ?? '',
        latitude: (json['latitude'] as num).toDouble(),
        longitude: (json['longitude'] as num).toDouble(),
        status: ReportStatus.fromApi(json['status']),
        observedAt: DateTime.parse(json['observed_at'] as String),
        createdAt: DateTime.parse(json['created_at'] as String),
        wardNameEn: json['ward_name_en'] as String?,
        wardNameNe: json['ward_name_ne'] as String?,
        inPilotArea: (json['in_pilot_area'] as bool?) ?? false,
        reporterMessage: (json['reporter_message'] as String?) ?? '',
        reviewedAt: json['reviewed_at'] == null ? null : DateTime.parse(json['reviewed_at'] as String),
        isSimulated: (json['is_simulated'] as bool?) ?? false,
        photos: [
          for (final p in (json['photos'] as List?) ?? const [])
            ReportPhotoRef.fromJson(p as Map<String, dynamic>),
        ],
      );
}

/// The ward at a point, for the preview while choosing the location (/api/wards/locate).
class WardAtPoint {
  const WardAtPoint({required this.id, required this.nameEn, required this.nameNe, required this.isPilot, this.isSimulated = false});
  final int id;
  final String nameEn;
  final String nameNe;
  final bool isPilot;
  final bool isSimulated;

  String name(AppLanguage l) => l == AppLanguage.ne && nameNe.trim().isNotEmpty ? nameNe : nameEn;

  /// The locate answer is one GeoJSON feature.
  factory WardAtPoint.fromGeoJsonFeature(Map<String, dynamic> feature) {
    final props = feature['properties'] as Map<String, dynamic>;
    return WardAtPoint(
      id: feature['id'] as int,
      nameEn: props['name_en'] as String,
      nameNe: (props['name_ne'] as String?) ?? '',
      isPilot: (props['is_pilot'] as bool?) ?? false,
      isSimulated: props['data_source'] == 'SIMULATED',
    );
  }
}
