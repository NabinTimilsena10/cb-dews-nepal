import 'package:cb_dews_nepal/core/errors.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

import '../../fake_api.dart';
import '../../fixtures.dart';

void main() {
  test('loads alerts and ward names', () async {
    final repo = repoWith((req) async => switch (req.url.path) {
          '/api/alerts/active/' => jsonResponse([simulatedAlertJson()]),
          '/api/wards/' => jsonResponse(wardsGeoJson),
          _ => http.Response('not found', 404),
        });

    final data = await repo.fetchActiveAlerts();

    expect(data.alerts, hasLength(1));
    expect(data.alerts.first.titleNe, contains('बाढी')); // UTF-8 decoded correctly
    expect(data.wards[1]?.nameEn, 'Demo Ward A');
  });

  test('without wardIds asks for all active alerts (no ward filter)', () async {
    final asked = <Uri>[];
    final repo = repoWith((req) async {
      if (req.url.path == '/api/wards/') return jsonResponse(wardsGeoJson);
      asked.add(req.url);
      return jsonResponse([simulatedAlertJson()]);
    });

    await repo.fetchActiveAlerts();

    expect(asked, hasLength(1));
    expect(asked.single.queryParameters, isEmpty);
  });

  test('with wardIds asks once per ward, merges, removes duplicates, newest first', () async {
    // Alert 1 covers wards 1 and 2, so both answers contain it.
    final older = simulatedAlertJson(); // id 1, published 2026-12-18 21:22
    final newer = {...simulatedAlertJson(), 'id': 2, 'wards': [2], 'published_at': '2026-12-19T08:00:00+05:45'};
    final asked = <String?>[];
    final repo = repoWith((req) async {
      if (req.url.path == '/api/wards/') return jsonResponse(wardsGeoJson);
      final ward = req.url.queryParameters['ward'];
      asked.add(ward);
      return jsonResponse(ward == '1' ? [older] : [newer, older]);
    });

    final data = await repo.fetchActiveAlerts(wardIds: [1, 2]);

    expect(asked, unorderedEquals(['1', '2']));
    expect([for (final a in data.alerts) a.id], [2, 1]);
  });

  test('with wardIds, one ward failing fails the whole load (no half list)', () async {
    final repo = repoWith((req) async => req.url.queryParameters['ward'] == '2'
        ? http.Response('oops', 500)
        : jsonResponse([simulatedAlertJson()]));

    expect(repo.fetchActiveAlerts(wardIds: [1, 2]), throwsA(isA<ServerException>()));
  });

  test('still shows alerts when ward names fail to load', () async {
    final repo = repoWith((req) async => req.url.path == '/api/alerts/active/'
        ? jsonResponse([simulatedAlertJson()])
        : http.Response('error', 500));

    final data = await repo.fetchActiveAlerts();

    expect(data.alerts, hasLength(1));
    expect(data.wards, isEmpty);
  });

  test('empty list means no active alerts', () async {
    final repo = repoWith((req) async =>
        req.url.path == '/api/wards/' ? jsonResponse(wardsGeoJson) : jsonResponse([]));

    expect((await repo.fetchActiveAlerts()).alerts, isEmpty);
  });

  test('server down becomes NetworkException', () async {
    final repo = repoWith((req) async => throw http.ClientException('Connection refused'));

    expect(repo.fetchActiveAlerts(), throwsA(isA<NetworkException>()));
  });

  test('HTTP error becomes ServerException with the status code', () async {
    final repo = repoWith((req) async => http.Response('oops', 503));

    expect(
      repo.fetchActiveAlerts(),
      throwsA(isA<ServerException>().having((e) => e.statusCode, 'statusCode', 503)),
    );
  });

  test('wrong JSON shape becomes DataFormatException', () async {
    final repo = repoWith((req) async => jsonResponse({'not': 'a list'}));

    expect(repo.fetchActiveAlerts(), throwsA(isA<DataFormatException>()));
  });

  test('fetchWards marks SIMULATED wards as demo', () async {
    final repo = repoWith((req) async => jsonResponse({
          'type': 'FeatureCollection',
          'features': [
            {'id': 1, 'type': 'Feature', 'geometry': null, 'properties': {'name_en': 'Demo Ward A', 'name_ne': 'डेमो वडा A', 'data_source': 'SIMULATED'}},
            {'id': 2, 'type': 'Feature', 'geometry': null, 'properties': {'name_en': 'Ward 2', 'name_ne': 'वडा २', 'data_source': 'OFFICIAL'}},
          ],
        }));

    final wards = await repo.fetchWards();
    expect([for (final w in wards) w.isSimulated], [true, false]);
  });

  test('fetchAlert loads one alert; a cancelled one is a 404', () async {
    final repo = repoWith((req) async => req.url.path == '/api/alerts/1/'
        ? jsonResponse(simulatedAlertJson())
        : http.Response('{"detail": "Not found."}', 404));

    expect((await repo.fetchAlert(1)).id, 1);
    await expectLater(
      repo.fetchAlert(99),
      throwsA(isA<ServerException>().having((e) => e.statusCode, 'statusCode', 404)),
    );
  });
}
