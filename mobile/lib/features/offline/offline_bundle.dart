import 'package:latlong2/latlong.dart';

import '../../core/errors.dart';
import '../../core/language.dart';

/// What GET /api/offline-bundle/ returns: everything the Safety, Contacts and Centres
/// screens need, so they work with no connection. Saved on the phone by OfflineStore.

enum ContactCategory { police, fire, ambulance, disaster, traffic, other }

/// An emergency phone number, with where it comes from and when it was checked.
class EmergencyContact {
  const EmergencyContact({
    required this.id,
    required this.nameEn,
    required this.nameNe,
    required this.category,
    required this.phone,
    required this.sourceName,
    required this.sourceUrl,
    required this.verifiedOn,
    this.wardId,
    this.displayOrder = 100,
  });

  final int id;
  final String nameEn;
  final String nameNe;
  final ContactCategory category;

  /// Exactly as dialled, e.g. "100".
  final String phone;

  /// Null = a national number that works everywhere.
  final int? wardId;
  final String sourceName;
  final String sourceUrl;

  /// The day someone checked the number at the source (a date, no time).
  final DateTime verifiedOn;
  final int displayOrder;

  String name(AppLanguage l) => l == AppLanguage.ne && nameNe.trim().isNotEmpty ? nameNe : nameEn;

  factory EmergencyContact.fromJson(Map<String, dynamic> json) => EmergencyContact(
        id: json['id'] as int,
        nameEn: json['name_en'] as String,
        nameNe: (json['name_ne'] as String?) ?? '',
        category: ContactCategory.values.firstWhere(
          (c) => c.name.toUpperCase() == json['category'],
          orElse: () => ContactCategory.other,
        ),
        phone: json['phone'] as String,
        wardId: json['ward'] as int?,
        sourceName: json['source_name'] as String,
        sourceUrl: (json['source_url'] as String?) ?? '',
        verifiedOn: DateTime.parse(json['verified_on'] as String),
        displayOrder: (json['display_order'] as int?) ?? 100,
      );
}

enum GuidelineHazard { flood, landslide, heavyRain, general }

enum GuidelinePhase { before, during, after }

/// One piece of safety advice, e.g. "Before a flood: prepare an emergency bag".
class SafetyGuideline {
  const SafetyGuideline({
    required this.id,
    required this.hazard,
    required this.phase,
    required this.titleEn,
    required this.titleNe,
    required this.bodyEn,
    required this.bodyNe,
    required this.sourceName,
    this.sourceUrl = '',
    this.isPrototype = true,
    this.order = 100,
  });

  final int id;
  final GuidelineHazard hazard;
  final GuidelinePhase phase;
  final String titleEn;
  final String titleNe;
  final String bodyEn;
  final String bodyNe;
  final String sourceName;
  final String sourceUrl;

  /// Written for the prototype and not yet reviewed against official material.
  final bool isPrototype;
  final int order;

  String title(AppLanguage l) => l == AppLanguage.ne && titleNe.trim().isNotEmpty ? titleNe : titleEn;
  String body(AppLanguage l) => l == AppLanguage.ne && bodyNe.trim().isNotEmpty ? bodyNe : bodyEn;

  static const _hazards = {
    'FLOOD': GuidelineHazard.flood,
    'LANDSLIDE': GuidelineHazard.landslide,
    'HEAVY_RAIN': GuidelineHazard.heavyRain,
    'GENERAL': GuidelineHazard.general,
  };
  static const _phases = {
    'BEFORE': GuidelinePhase.before,
    'DURING': GuidelinePhase.during,
    'AFTER': GuidelinePhase.after,
  };

  factory SafetyGuideline.fromJson(Map<String, dynamic> json) => SafetyGuideline(
        id: json['id'] as int,
        hazard: _hazards[json['hazard']] ?? GuidelineHazard.general,
        phase: _phases[json['phase']] ?? GuidelinePhase.before,
        titleEn: json['title_en'] as String,
        titleNe: (json['title_ne'] as String?) ?? '',
        bodyEn: json['body_en'] as String,
        bodyNe: (json['body_ne'] as String?) ?? '',
        sourceName: json['source_name'] as String,
        sourceUrl: (json['source_url'] as String?) ?? '',
        isPrototype: (json['is_prototype'] as bool?) ?? true,
        order: (json['order'] as int?) ?? 100,
      );
}

/// A ward with its boundary, for drawing on the map.
class MapWard {
  const MapWard({
    required this.id,
    required this.nameEn,
    required this.nameNe,
    required this.rings,
    this.isSimulated = false,
    this.sourceName = '',
    this.licence = '',
  });

  final int id;
  final String nameEn;
  final String nameNe;

  /// The outer edge of each part of the ward (holes are not needed to highlight it).
  final List<List<LatLng>> rings;
  final bool isSimulated;

  /// Where the boundary comes from and its licence (attribution), e.g. OpenStreetMap / ODbL.
  final String sourceName;
  final String licence;

  String name(AppLanguage l) => l == AppLanguage.ne && nameNe.trim().isNotEmpty ? nameNe : nameEn;

  /// A GeoJSON MultiPolygon feature. Coordinates are [longitude, latitude].
  factory MapWard.fromGeoJsonFeature(Map<String, dynamic> feature) {
    final props = feature['properties'] as Map<String, dynamic>;
    final geometry = feature['geometry'] as Map<String, dynamic>?;
    final polygons = (geometry?['coordinates'] as List?) ?? const [];
    return MapWard(
      id: feature['id'] as int,
      nameEn: props['name_en'] as String,
      nameNe: (props['name_ne'] as String?) ?? '',
      isSimulated: props['data_source'] == 'SIMULATED',
      sourceName: (props['source_name'] as String?) ?? '',
      licence: (props['licence'] as String?) ?? '',
      rings: [
        for (final polygon in polygons)
          [for (final point in (polygon as List).first as List) LatLng(_num(point, 1), _num(point, 0))],
      ],
    );
  }
}

/// A safe place to go during a flood or landslide.
class EvacuationCentre {
  const EvacuationCentre({
    required this.id,
    required this.nameEn,
    required this.nameNe,
    required this.location,
    required this.capacity,
    this.wardId,
    this.facilities = '',
    this.contactPhone = '',
    this.isSimulated = false,
    this.sourceName = '',
    this.verifiedOn,
  });

  final int id;
  final String nameEn;
  final String nameNe;
  final LatLng location;
  final int? wardId;
  final int capacity;
  final String facilities;
  final String contactPhone;

  /// Demo data, not a real centre.
  final bool isSimulated;

  /// Who verified the centre and when (every real centre has both).
  final String sourceName;
  final DateTime? verifiedOn;

  String name(AppLanguage l) => l == AppLanguage.ne && nameNe.trim().isNotEmpty ? nameNe : nameEn;

  /// A GeoJSON Point feature. Coordinates are [longitude, latitude].
  factory EvacuationCentre.fromGeoJsonFeature(Map<String, dynamic> feature) {
    final props = feature['properties'] as Map<String, dynamic>;
    final point = (feature['geometry'] as Map<String, dynamic>)['coordinates'] as List;
    return EvacuationCentre(
      id: feature['id'] as int,
      nameEn: props['name_en'] as String,
      nameNe: (props['name_ne'] as String?) ?? '',
      location: LatLng(_num(point, 1), _num(point, 0)),
      wardId: props['ward'] as int?,
      capacity: (props['capacity'] as int?) ?? 0,
      facilities: (props['facilities'] as String?) ?? '',
      contactPhone: (props['contact_phone'] as String?) ?? '',
      isSimulated: props['data_source'] == 'SIMULATED',
      sourceName: (props['source_name'] as String?) ?? '',
      verifiedOn: DateTime.tryParse((props['verified_on'] as String?) ?? ''),
    );
  }
}

double _num(List point, int index) => (point[index] as num).toDouble();

/// Everything for offline use, as downloaded from the server.
class OfflineBundle {
  const OfflineBundle({
    required this.version,
    required this.contacts,
    required this.guidelines,
    required this.wards,
    required this.centres,
    this.updatedAt,
  });

  /// Changes whenever anything in the bundle changes.
  final String version;

  /// When the content was last changed on the server.
  final DateTime? updatedAt;
  final List<EmergencyContact> contacts;
  final List<SafetyGuideline> guidelines;
  final List<MapWard> wards;
  final List<EvacuationCentre> centres;

  /// The national number for [category] that comes first, or null if there is none.
  EmergencyContact? national(ContactCategory category) {
    final matches = contacts.where((c) => c.wardId == null && c.category == category).toList()
      ..sort((a, b) => a.displayOrder.compareTo(b.displayOrder));
    return matches.firstOrNull;
  }

  /// Reads the server's JSON. Throws DataFormatException if it is not in the expected shape,
  /// so a broken answer never replaces a good saved copy.
  factory OfflineBundle.fromJson(Object? json) {
    try {
      final map = json as Map<String, dynamic>;
      List features(String key) => ((map[key] as Map<String, dynamic>)['features'] as List);
      return OfflineBundle(
        version: map['version'] as String,
        updatedAt: map['updated_at'] == null ? null : DateTime.parse(map['updated_at'] as String),
        contacts: [for (final c in map['contacts'] as List) EmergencyContact.fromJson(c as Map<String, dynamic>)],
        guidelines: [for (final g in map['guidelines'] as List) SafetyGuideline.fromJson(g as Map<String, dynamic>)],
        wards: [for (final w in features('wards')) MapWard.fromGeoJsonFeature(w as Map<String, dynamic>)],
        centres: [for (final c in features('evacuation_centres')) EvacuationCentre.fromGeoJsonFeature(c as Map<String, dynamic>)],
      );
    } on Object catch (e) {
      if (e is DataFormatException) rethrow;
      throw DataFormatException('offline bundle: $e');
    }
  }
}
