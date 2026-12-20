import 'dart:io';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/core/server_address.dart';
import 'package:cb_dews_nepal/features/settings/server_settings.dart';
import 'package:cb_dews_nepal/features/settings/settings_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../fake_api.dart';

const lanDemo = ServerAddressPolicy(allowLanHttp: true, allowLocalhostHttp: true);
const standardRelease = ServerAddressPolicy(allowLanHttp: false, allowLocalhostHttp: false);
const defaultAddress = 'http://localhost:8000';

/// The app's one ApiClient, the saved settings, and the ServerSettings under test.
/// Every test HTTP request (also "Test connection") is answered by [handler].
Future<(ServerSettings, ApiClient, SettingsStore, List<Uri>)> setUpServer({
  Future<http.Response> Function(http.Request)? handler,
  ServerAddressPolicy policy = lanDemo,
  Map<String, Object> saved = const {},
}) async {
  SharedPreferences.setMockInitialValues(saved);
  final store = await SettingsStore.open();
  final asked = <Uri>[];
  final client = MockClient((request) async {
    asked.add(request.url);
    return (handler ?? (_) async => jsonResponse({'status': 'ok'}))(request);
  });
  final api = ApiClient(baseUrl: ServerSettings.startAddress(store, policy, defaultAddress), httpClient: client);
  final server = ServerSettings(
    api: api,
    store: store,
    policy: policy,
    defaultAddress: defaultAddress,
    isLanDemo: policy.allowLanHttp,
    newHttpClient: () => client,
  );
  return (server, api, store, asked);
}

void main() {
  group('Test connection', () {
    test('a working CB-DEWS server: GET /api/health/ answers status ok', () async {
      final (server, _, _, asked) = await setUpServer(
        handler: (_) async => jsonResponse({'status': 'ok', 'database': 'reachable', 'postgis_version': '3.5'}),
      );
      final result = await server.test('192.168.1.95');
      expect(result.outcome, ConnectionOutcome.ok);
      expect(asked.single.toString(), 'http://192.168.1.95/api/health/');
    });

    test('testing does not switch the app to that server', () async {
      final (server, api, _, _) = await setUpServer();
      await server.test('http://192.168.1.95');
      expect(api.baseUrl, defaultAddress);
      expect(server.current, defaultAddress);
    });

    test('a refused address is not even tried', () async {
      final (server, _, _, asked) = await setUpServer(policy: standardRelease);
      final result = await server.test('http://192.168.1.95');
      expect(result.outcome, ConnectionOutcome.invalidAddress);
      expect(result.problem, AddressProblem.httpsRequired);
      expect(asked, isEmpty);
    });

    test('no answer (firewall, other Wi-Fi) = unreachable', () async {
      final (server, _, _, _) = await setUpServer(
        handler: (_) async => throw const SocketException('Connection refused'),
      );
      expect((await server.test('http://192.168.1.95')).outcome, ConnectionOutcome.unreachable);
    });

    test('a web page that is not CB-DEWS (e.g. the router) = notCbDews', () async {
      final (server, _, _, _) = await setUpServer(handler: (_) async => http.Response('<html>Router</html>', 200));
      expect((await server.test('http://192.168.1.1')).outcome, ConnectionOutcome.notCbDews);

      final (server404, _, _, _) = await setUpServer(handler: (_) async => http.Response('Not found', 404));
      expect((await server404.test('http://192.168.1.1')).outcome, ConnectionOutcome.notCbDews);
    });

    test('our server with its database down (503) = serverProblem with the code', () async {
      final (server, _, _, _) = await setUpServer(
        handler: (_) async => jsonResponse({'status': 'error', 'database': 'unavailable'}, 503),
      );
      final result = await server.test('http://192.168.1.95');
      expect(result.outcome, ConnectionOutcome.serverProblem);
      expect(result.statusCode, 503);
    });
  });

  group('Use this address', () {
    test('switches every later API call to the new server and saves it', () async {
      final (server, api, store, asked) = await setUpServer();
      var told = 0;
      server.addListener(() => told++);

      expect(await server.apply(' 192.168.1.95/ '), isNull);

      expect(server.current, 'http://192.168.1.95');
      expect(store.serverAddress, 'http://192.168.1.95');
      expect(told, 1);
      await api.getJson('/api/wards/');
      expect(asked.last.toString(), 'http://192.168.1.95/api/wards/');
    });

    test('beforeChange runs first, while the app still talks to the old server', () async {
      final (server, api, _, _) = await setUpServer();
      String? addressDuringBeforeChange;
      server.beforeChange = () async => addressDuringBeforeChange = api.baseUrl;

      await server.apply('http://192.168.1.95');
      expect(addressDuringBeforeChange, defaultAddress);
    });

    test('a refused address changes nothing', () async {
      final (server, _, store, _) = await setUpServer();
      var calledBefore = false;
      server.beforeChange = () async => calledBefore = true;

      expect(await server.apply('http://8.8.8.8'), AddressProblem.httpOnlyOnLocalNetwork);
      expect(server.current, defaultAddress);
      expect(store.serverAddress, isNull);
      expect(calledBefore, isFalse);
    });

    test('the same address again does nothing (no logout)', () async {
      final (server, _, _, _) = await setUpServer(saved: {'settings.server_address': 'http://192.168.1.95'});
      var calledBefore = false;
      server.beforeChange = () async => calledBefore = true;
      expect(await server.apply('http://192.168.1.95/'), isNull);
      expect(calledBefore, isFalse);
    });

    test('back to the default forgets the saved address', () async {
      final (server, _, store, _) = await setUpServer(saved: {'settings.server_address': 'http://192.168.1.95'});
      expect(server.isDefault, isFalse);
      await server.apply(null);
      expect(server.current, defaultAddress);
      expect(server.isDefault, isTrue);
      expect(store.serverAddress, isNull);
    });
  });

  group('address at start', () {
    test('the saved address is used', () async {
      final (server, _, _, _) = await setUpServer(saved: {'settings.server_address': 'http://192.168.1.95'});
      expect(server.current, 'http://192.168.1.95');
    });

    test('an address this build does not accept falls back to the default', () async {
      // E.g. saved by the LAN demo build, then the standard release build was installed.
      final (server, _, _, _) = await setUpServer(
        policy: standardRelease,
        saved: {'settings.server_address': 'http://192.168.1.95'},
      );
      expect(server.current, defaultAddress);
    });
  });
}
