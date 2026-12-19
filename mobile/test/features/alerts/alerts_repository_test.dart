import 'dart:convert';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/features/alerts/alerts_repository.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import '../../fixtures.dart';

/// Builds a repository whose HTTP calls are answered by [handler] instead of a real server.
AlertsRepository repoWith(Future<http.Response> Function(http.Request) handler) =>
    AlertsRepository(ApiClient(baseUrl: 'http://localhost:8000', httpClient: MockClient(handler)));

http.Response jsonResponse(Object body, [int status = 200]) => http.Response.bytes(
      utf8.encode(jsonEncode(body)), // bytes, so Nepali text is sent as real UTF-8
      status,
      headers: {'content-type': 'application/json'},
    );

const wardsGeoJson = {
  'type': 'FeatureCollection',
  'features': [
    {
      'id': 1,
      'type': 'Feature',
      'geometry': null,
      'properties': {'name_en': 'Demo Ward A', 'name_ne': 'डेमो वडा A'},
    },
  ],
};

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
