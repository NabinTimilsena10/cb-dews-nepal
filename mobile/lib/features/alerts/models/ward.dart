import '../../../core/language.dart';

/// A ward's id and names, used to show "Pokhara-9" instead of a bare id on alert cards.
/// Read from the public GET /api/wards/ (a GeoJSON FeatureCollection); the map
/// shapes are ignored here. Also used by the setup screen to choose wards. This may move to a "geo" feature when the map screen is added.
class Ward {
  const Ward({
    required this.id,
    required this.nameEn,
    required this.nameNe,
    this.isSimulated = false,
    this.isTest = false,
    this.sourceName = '',
    this.licence = '',
  });

  final int id;
  final String nameEn;
  final String nameNe;

  /// True for demo wards (data_source SIMULATED): not a real boundary.
  final bool isSimulated;

  /// A made-up TEST ward. The server only sends these to the integration-test builds.
  final bool isTest;

  /// Where the boundary comes from and its licence, e.g. "OpenStreetMap",
  /// "ODbL 1.0 - © OpenStreetMap contributors". Empty for demo wards.
  final String sourceName;
  final String licence;

  String name(AppLanguage l) =>
      l == AppLanguage.ne && nameNe.trim().isNotEmpty ? nameNe : nameEn;

  /// One GeoJSON feature: {"id": 1, "properties": {"name_en": ..., "name_ne": ...}}
  factory Ward.fromGeoJsonFeature(Map<String, dynamic> feature) {
    final props = feature['properties'] as Map<String, dynamic>;
    return Ward(
      id: feature['id'] as int,
      nameEn: props['name_en'] as String,
      nameNe: (props['name_ne'] as String?) ?? '',
      isSimulated: props['data_source'] == 'SIMULATED',
      isTest: (props['is_test'] as bool?) ?? false,
      sourceName: (props['source_name'] as String?) ?? '',
      licence: (props['licence'] as String?) ?? '',
    );
  }
}
