import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import 'errors.dart';

/// One file in a multipart upload (e.g. a report photo). The server works out the image
/// type from the bytes themselves, so no content type is sent.
class UploadFile {
  const UploadFile({required this.field, required this.filename, required this.bytes});
  final String field;
  final String filename;
  final Uint8List bytes;
}

/// Talks to the Django API. Every failure becomes one of the AppException types.
///
/// [accessToken]: when given, the request is sent as that logged-in user
/// ("Authorization: Bearer ..."). Refreshing expired tokens is done by AuthSession.
///
/// [baseUrl] is the server, e.g. "http://localhost:8000". It can be changed while the app
/// runs (Settings > Advanced > Server address); every later request goes to the new one.
///
/// [includeTestWards]: only for the on-phone integration tests. Every GET then asks for the
/// made-up TEST wards too (?include_test=true), which the server hides from everyone else.
class ApiClient {
  ApiClient({
    required String baseUrl,
    http.Client? httpClient,
    this.timeout = const Duration(seconds: 10),
    this.uploadTimeout = const Duration(seconds: 90),
    this.includeTestWards = false,
  })  : _baseUri = Uri.parse(baseUrl),
        _http = httpClient ?? http.Client();

  Uri _baseUri;
  final http.Client _http;

  /// The server every request goes to, without a trailing "/".
  String get baseUrl => _baseUri.toString().replaceFirst(RegExp(r'/+$'), '');
  set baseUrl(String value) => _baseUri = Uri.parse(value);
  final Duration timeout;

  /// Photo uploads on a slow mobile network can take much longer than a normal request.
  final Duration uploadTimeout;

  final bool includeTestWards;

  Uri resolve(String path) => _baseUri.resolve(path);

  /// GET [path] (e.g. "/api/alerts/active/") and return the decoded JSON.
  Future<Object?> getJson(String path, {String? accessToken}) => _send(
        () => _http.get(_forReading(resolve(path)), headers: _headers(accessToken)),
      );

  Uri _forReading(Uri uri) => includeTestWards
      ? uri.replace(queryParameters: {...uri.queryParameters, 'include_test': 'true'})
      : uri;

  /// GET [path] and return the raw bytes (e.g. a photo).
  Future<Uint8List> getBytes(String path, {String? accessToken}) async {
    final response = await _request(
      () => _http.get(resolve(path), headers: {..._headers(accessToken), 'Accept': '*/*'}),
      timeout,
    );
    return response.bodyBytes;
  }

  /// POST [body] as JSON to [path]. Returns the decoded JSON, or null for an empty
  /// answer (e.g. 204 No Content).
  Future<Object?> postJson(String path, Map<String, Object?> body, {String? accessToken}) => _send(
        () => _http.post(
          resolve(path),
          headers: {..._headers(accessToken), 'Content-Type': 'application/json'},
          body: jsonEncode(body),
        ),
      );

  /// POST form [fields] and [files] as multipart/form-data (how photos are uploaded).
  Future<Object?> postMultipart(
    String path, {
    required Map<String, String> fields,
    List<UploadFile> files = const [],
    String? accessToken,
  }) =>
      _send(() async {
        final request = http.MultipartRequest('POST', resolve(path))
          ..headers.addAll(_headers(accessToken))
          ..fields.addAll(fields)
          ..files.addAll([
            for (final f in files)
              http.MultipartFile.fromBytes(f.field, f.bytes, filename: f.filename),
          ]);
        return http.Response.fromStream(await _http.send(request));
      }, uploadTimeout);

  Map<String, String> _headers(String? accessToken) => {
        'Accept': 'application/json',
        if (accessToken != null) 'Authorization': 'Bearer $accessToken',
      };

  /// Runs one request and turns every kind of failure into an AppException.
  Future<Object?> _send(Future<http.Response> Function() request, [Duration? limit]) async {
    final response = await _request(request, limit ?? timeout);
    if (response.bodyBytes.isEmpty) return null;
    return _decode(response);
  }

  Future<http.Response> _request(Future<http.Response> Function() request, Duration limit) async {
    final http.Response response;
    try {
      response = await request().timeout(limit);
    } on TimeoutException {
      throw const NetworkException('timeout');
    } on Exception catch (e) {
      // http wraps connection errors (refused, no route, DNS) in ClientException.
      throw NetworkException(e.toString());
    }
    final status = response.statusCode;
    if (status >= 200 && status < 300) return response;
    throw _errorFor(response);
  }

  Object? _decode(http.Response response) {
    try {
      // Decode the raw bytes as UTF-8 ourselves so Nepali text is never garbled,
      // even if the server's Content-Type header has no charset.
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException catch (e) {
      throw DataFormatException('invalid JSON: ${e.message}');
    }
  }

  /// Turns an error answer into the right exception, keeping the server's reasons.
  AppException _errorFor(http.Response response) {
    final body = _tryDecode(response);
    switch (response.statusCode) {
      case 400:
        return parseValidationErrors(body);
      case 401:
        return body is Map
            ? UnauthorizedException('${body['detail'] ?? ''}', body['code'] is String ? body['code'] as String : null)
            : const UnauthorizedException();
      case 429:
        final seconds = int.tryParse(response.headers['retry-after'] ?? '');
        return RateLimitedException(seconds == null ? null : Duration(seconds: seconds));
      default:
        return ServerException(response.statusCode);
    }
  }

  Object? _tryDecode(http.Response response) {
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } on FormatException {
      return null;
    }
  }

  void close() => _http.close();
}

/// Reads Django REST Framework's 400 answer: {"field": ["message", ...], "detail": "..."}.
ValidationException parseValidationErrors(Object? body) {
  if (body is! Map) return const ValidationException();
  final fields = <String, List<String>>{};
  final general = <String>[];
  body.forEach((key, value) {
    final messages = switch (value) {
      String text => [text],
      List list => [for (final item in list) '$item'],
      Map map => [for (final item in map.values) '$item'], // nested, e.g. photos: {0: [...]}
      _ => ['$value'],
    };
    if (key == 'detail' || key == 'non_field_errors') {
      general.addAll(messages);
    } else {
      fields['$key'] = messages;
    }
  });
  return ValidationException(fieldErrors: fields, general: general);
}
