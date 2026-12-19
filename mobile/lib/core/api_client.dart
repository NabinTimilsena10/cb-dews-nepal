import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'errors.dart';

/// Talks to the Django API. Every failure becomes one of the AppException types.
class ApiClient {
  ApiClient({
    required String baseUrl,
    http.Client? httpClient,
    this.timeout = const Duration(seconds: 10),
  })  : _baseUri = Uri.parse(baseUrl),
        _http = httpClient ?? http.Client();

  final Uri _baseUri;
  final http.Client _http;
  final Duration timeout;

  /// GET [path] (e.g. "/api/alerts/active/") and return the decoded JSON.
  Future<Object?> getJson(String path) => _send(
        () => _http.get(_baseUri.resolve(path), headers: {'Accept': 'application/json'}),
      );

  /// POST [body] as JSON to [path]. Returns the decoded JSON, or null for an empty
  /// answer (e.g. 204 No Content).
  Future<Object?> postJson(String path, Map<String, Object?> body) => _send(
        () => _http.post(
          _baseUri.resolve(path),
          headers: {'Accept': 'application/json', 'Content-Type': 'application/json'},
          body: jsonEncode(body),
        ),
      );

  /// Runs one request and turns every kind of failure into an AppException.
  Future<Object?> _send(Future<http.Response> Function() request) async {
    final http.Response response;
    try {
      response = await request().timeout(timeout);
    } on TimeoutException {
      throw const NetworkException('timeout');
    } on Exception catch (e) {
      // http wraps connection errors (refused, no route, DNS) in ClientException.
      throw NetworkException(e.toString());
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw ServerException(response.statusCode);
    }
    if (response.bodyBytes.isEmpty) return null;
    try {
      // Decode the raw bytes as UTF-8 ourselves so Nepali text is never garbled,
      // even if the server's Content-Type header has no charset.
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException catch (e) {
      throw DataFormatException('invalid JSON: ${e.message}');
    }
  }

  void close() => _http.close();
}
