// A bundle shaped exactly like GET /api/offline-bundle/. The national numbers are the real,
// verified ones the backend seeds; the wards and centres are SIMULATED demo data.
import 'dart:io';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/features/offline/offline_content.dart';
import 'package:cb_dews_nepal/features/offline/offline_store.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const ncell = 'https://www.ncell.com.np/en/individual/emergency-services-information';

Map<String, Object?> contact(int id, String phone, String category, String nameEn, String nameNe,
        {int order = 10, int? ward, String source = 'Ncell emergency services page', String url = ncell}) =>
    {
      'id': id,
      'name_en': nameEn,
      'name_ne': nameNe,
      'category': category,
      'phone': phone,
      'ward': ward,
      'source_name': source,
      'source_url': url,
      'verified_on': '2026-12-20',
      'display_order': order,
    };

Map<String, Object?> guideline(int id, String hazard, String phase, String titleEn, {int order = 10, bool prototype = true}) => {
      'id': id,
      'hazard': hazard,
      'phase': phase,
      'title_en': titleEn,
      'title_ne': 'ने: $titleEn',
      'body_en': 'Body of $titleEn.',
      'body_ne': 'विवरण: $titleEn',
      'source_name': 'CB-DEWS prototype content (to be reviewed against official NDRRMA / Nepal Red Cross material)',
      'source_url': '',
      'is_prototype': prototype,
      'order': order,
      'version': 1,
      'updated_at': '2026-12-20T06:00:00Z',
    };

/// A rectangular ward. Coordinates are [longitude, latitude], as in GeoJSON. [openData]: a
/// real ward with its OpenStreetMap source (like Pokhara-9), otherwise a SIMULATED demo ward.
Map<String, Object?> ward(int id, String name, double west, double south, double east, double north,
        {bool openData = false}) =>
    {
      'id': id,
      'type': 'Feature',
      'geometry': {
        'type': 'MultiPolygon',
        'coordinates': [
          [
            [
              [west, south], [east, south], [east, north], [west, north], [west, south],
            ],
          ],
        ],
      },
      'properties': {
        'name_en': name,
        'name_ne': 'डेमो $name',
        'ward_number': id,
        'municipality': 'Pokhara',
        'is_pilot': true,
        'data_source': openData ? 'OPEN_DATA' : 'SIMULATED',
        if (openData) 'source_name': 'OpenStreetMap',
        if (openData) 'licence': 'ODbL 1.0 - © OpenStreetMap contributors',
      },
    };

/// A centre: SIMULATED, or with [verifiedBy] a real one with its source and verified date.
Map<String, Object?> centre(int id, String name, double lng, double lat, {int? ward, String phone = '', String? verifiedBy}) => {
      'id': id,
      'type': 'Feature',
      'geometry': {'type': 'Point', 'coordinates': [lng, lat]},
      'properties': {
        'name_en': name,
        'name_ne': 'ने $name',
        'ward': ward,
        'capacity': 120,
        'facilities': 'Drinking water, toilets',
        'contact_phone': phone,
        'is_active': true,
        'data_source': verifiedBy == null ? 'SIMULATED' : 'OFFICIAL',
        'source_name': ?verifiedBy,
        if (verifiedBy != null) 'verified_on': '2026-12-19',
      },
    };

Map<String, Object?> bundleJson({
  String version = 'v1',
  List<Map<String, Object?>>? contacts,
  List<Map<String, Object?>>? wards,
  List<Map<String, Object?>>? centres,
}) =>
    {
      'version': version,
      'updated_at': '2026-12-20T06:00:00Z',
      'generated_at': '2026-12-20T06:05:00Z',
      'contacts': contacts ??
          [
            contact(1, '100', 'POLICE', 'Nepal Police', 'नेपाल प्रहरी', order: 10),
            contact(2, '102', 'AMBULANCE', 'Ambulance', 'एम्बुलेन्स', order: 20),
            contact(3, '101', 'FIRE', 'Fire brigade', 'दमकल', order: 30),
            contact(4, '1234', 'DISASTER', 'Disaster hotline (district emergency operation centre)',
                'विपद् हेल्पलाइन (जिल्ला आपतकालीन कार्यसञ्चालन केन्द्र)',
                order: 40,
                source: 'Ministry of Home Affairs, reported by Republica',
                url: 'https://myrepublica.nagariknetwork.com/news/disaster-related-hotline-number-1234-comes-into-operation-in-all-districts-34-45.html'),
            contact(5, '103', 'TRAFFIC', 'Traffic Police', 'ट्राफिक प्रहरी', order: 50),
            contact(6, '104', 'OTHER', 'Missing child', 'हराएका बालबालिका', order: 60),
          ],
      'guidelines': [
        guideline(1, 'FLOOD', 'DURING', 'Move to higher ground'),
        guideline(2, 'FLOOD', 'BEFORE', 'Know your way out', order: 20),
        guideline(3, 'FLOOD', 'BEFORE', 'Prepare an emergency bag', order: 10),
        guideline(4, 'LANDSLIDE', 'AFTER', 'Keep away from the slide area'),
      ],
      'wards': {
        'type': 'FeatureCollection',
        'features': wards ??
            [
              ward(1, 'Demo Ward A', 83.970, 28.200, 83.980, 28.210),
              ward(2, 'Demo Ward B', 83.985, 28.215, 83.995, 28.225),
            ],
      },
      'evacuation_centres': {
        'type': 'FeatureCollection',
        'features': centres ??
            [
              centre(1, 'Demo Centre A', 83.975, 28.205, ward: 1),
              centre(2, 'Demo Centre B', 83.990, 28.220, ward: 2, phone: '9800000000'),
            ],
      },
    };

/// An ApiClient whose requests are answered by [handler]; [requests] counts them.
class BundleServer {
  BundleServer(this.handler);
  Future<http.Response> Function(http.Request) handler;
  int requests = 0;

  ApiClient client() => ApiClient(
        baseUrl: 'http://localhost:8000',
        httpClient: MockClient((r) {
          requests++;
          return handler(r);
        }),
      );
}

/// OfflineContent with the real store in [dir] and the real built-in asset file.
OfflineContent contentWith(ApiClient api, String dir, {DateTime Function()? clock}) => OfflineContent(
      api: api,
      store: OfflineStore(File('$dir/offline_bundle.json')),
      loadBuiltIn: () => File('assets/offline/built_in_contacts.json').readAsString(),
      clock: clock,
    );
