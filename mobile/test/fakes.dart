// Fakes shared by the account and report tests. Every person, number and token is made up.
import 'dart:convert';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/features/auth/auth_session.dart';
import 'package:cb_dews_nepal/features/auth/token_store.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Secure storage kept in memory. [failReads] imitates Android's "decryption failed" after a
/// reinstall: like the real plugin (resetOnError), the values are wiped and nothing is read.
class MemorySecureStore implements SecureStore {
  final Map<String, String> values = {};
  bool failReads = false;

  @override
  Future<String?> read(String key) async {
    if (failReads) {
      values.clear();
      return null;
    }
    return values[key];
  }

  @override
  Future<void> write(String key, String value) async => values[key] = value;

  @override
  Future<void> deleteAll() async => values.clear();
}

/// A JWT-shaped token that expires at [exp]. The signature is fake: the app never checks it.
String fakeJwt(DateTime exp, {String id = 'a'}) {
  String part(Map<String, Object> json) => base64Url.encode(utf8.encode(jsonEncode(json))).replaceAll('=', '');
  return '${part({'alg': 'HS256'})}.${part({'exp': exp.millisecondsSinceEpoch ~/ 1000, 'jti': id})}.c2ln';
}

const testUser = {
  'id': 7,
  'phone': '9812345678',
  'full_name': 'Test Citizen',
  'email': '',
  'role': 'CITIZEN',
  'preferred_language': 'en',
  'is_staff': false,
};

http.Response json(Object? body, [int status = 200, Map<String, String> headers = const {}]) => http.Response.bytes(
      body == null ? const [] : utf8.encode(jsonEncode(body)),
      status,
      headers: {'content-type': 'application/json', ...headers},
    );

/// A fake server: [handler] answers each request; [requests] records them in order.
class FakeServer {
  FakeServer(this.handler);
  Future<http.Response> Function(http.Request request) handler;
  final List<http.Request> requests = [];

  ApiClient client() => ApiClient(
        baseUrl: 'http://localhost:8000',
        httpClient: MockClient((request) {
          requests.add(request);
          return handler(request);
        }),
      );

  List<String> get paths => [for (final r in requests) r.url.path];
}

/// An AuthSession over [server], already logged in with tokens that are valid for an hour.
Future<(AuthSession, MemorySecureStore)> loggedInSession(FakeServer server) async {
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  final secure = MemorySecureStore();
  final session = AuthSession(server.client(), TokenStore(secure, prefs));
  final original = server.handler;
  server.handler = (_) async => json({
        'access': fakeJwt(DateTime.now().add(const Duration(hours: 1))),
        'refresh': 'refresh-1',
        'user': testUser,
      });
  await session.login(phone: '9812345678', password: 'Test-pass-4821');
  server.handler = original;
  server.requests.clear();
  return (session, secure);
}
