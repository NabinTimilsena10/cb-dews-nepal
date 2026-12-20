import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

/// Test wards are asked for only by the integration-test builds (includeTestWards).
void main() {
  Future<Uri> requestedUrl(String path, {required bool includeTestWards}) async {
    late Uri seen;
    final api = ApiClient(
      baseUrl: 'http://localhost:8000',
      includeTestWards: includeTestWards,
      httpClient: MockClient((request) async {
        seen = request.url;
        return http.Response('[]', 200);
      }),
    );
    await api.getJson(path);
    return seen;
  }

  test('a normal build never asks for test wards', () async {
    expect((await requestedUrl('/api/wards/', includeTestWards: false)).query, '');
  });

  test('a test build adds include_test=true and keeps the other parameters', () async {
    final url = await requestedUrl('/api/alerts/active/?ward=1', includeTestWards: true);
    expect(url.path, '/api/alerts/active/');
    expect(url.queryParameters, {'ward': '1', 'include_test': 'true'});
  });
}
