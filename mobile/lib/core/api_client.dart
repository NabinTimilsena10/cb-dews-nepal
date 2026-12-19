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
  Future<Object?> getJson(String path) async {
    final uri = _baseUri.resolve(path);
    final http.Response response;
    try {
      response = await _http
          .get(uri, headers: {'Accept': 'application/json'})
          .timeout(timeout);
    } on TimeoutException {
      throw const NetworkException('timeout');
    } on Exception catch (e) {
      // http wraps connection errors (refused, no route, DNS) in ClientException.
      throw NetworkException(e.toString());
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw ServerException(response.statusCode);
    }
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
