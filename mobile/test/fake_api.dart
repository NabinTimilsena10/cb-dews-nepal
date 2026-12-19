// Helpers that let tests answer the app's HTTP requests without a real server.
import 'dart:convert';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/features/alerts/alerts_repository.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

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
