import 'dart:convert';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/push/device_registration.dart';
import 'package:cb_dews_nepal/features/settings/settings_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

const fid = 'cSIMULATEDfid-test_001'; // made-up FID, 22 characters like a real one
const nepaliWardA = UserSettings(language: AppLanguage.ne, wardIds: [2, 1]);

/// A registrar whose server is fake: it records every request and answers [status].
class Harness {
  final requests = <http.Request>[];
  int status = 201;
  DateTime now = DateTime.utc(2026, 12, 19, 8);
  late final SettingsStore store;
  late final DeviceRegistrar registrar;

  Future<void> setUp() async {
    SharedPreferences.setMockInitialValues({});
    store = await SettingsStore.open();
    final api = ApiClient(
      baseUrl: 'http://localhost:8000',
      httpClient: MockClient((request) async {
        requests.add(request);
        return http.Response(status == 204 ? '' : '{}', status);
      }),
    );
    registrar = DeviceRegistrar(api, store, clock: () => now);
  }

  Map<String, dynamic> lastBody() => jsonDecode(requests.last.body) as Map<String, dynamic>;
}

void main() {
  late Harness h;
  setUp(() async {
    h = Harness();
    await h.setUp();
  });

  test('registration payload matches the backend API', () {
    final json = const DeviceRegistration(fid: fid, settings: nepaliWardA).toJson();
    expect(json, {
      'push_id': fid,
      'push_id_type': 'FID',
      'platform': 'ANDROID',
      'language': 'ne',
      'ward_ids': [1, 2], // sorted, so the same choice always looks the same
    });
  });

  test('first sync posts the registration', () async {
    final sent = await h.registrar.sync(const DeviceRegistration(fid: fid, settings: nepaliWardA));

    expect(sent, isTrue);
    expect(h.requests.single.method, 'POST');
    expect(h.requests.single.url.path, '/api/devices/register/');
    expect(h.requests.single.headers['Content-Type'], startsWith('application/json'));
    expect(h.lastBody()['push_id'], fid);
  });

  test('nothing changed: no second request', () async {
    const registration = DeviceRegistration(fid: fid, settings: nepaliWardA);
    await h.registrar.sync(registration);
    h.now = h.now.add(const Duration(hours: 3));

    expect(await h.registrar.sync(registration), isFalse);
    expect(h.requests, hasLength(1));
  });

  test('re-registers when wards, language or FID change', () async {
    await h.registrar.sync(const DeviceRegistration(fid: fid, settings: nepaliWardA));
    await h.registrar.sync(DeviceRegistration(fid: fid, settings: nepaliWardA.copyWith(wardIds: [1])));
    await h.registrar.sync(DeviceRegistration(fid: fid, settings: nepaliWardA.copyWith(wardIds: [1], language: AppLanguage.en)));
    await h.registrar.sync(DeviceRegistration(fid: 'dSIMULATEDfid-test_002', settings: nepaliWardA.copyWith(wardIds: [1], language: AppLanguage.en)));

    expect(h.requests, hasLength(4));
    expect(h.lastBody(), containsPair('push_id', 'dSIMULATEDfid-test_002'));
    expect(h.lastBody(), containsPair('language', 'en'));
  });

  test('re-registers after a day even if nothing changed', () async {
    const registration = DeviceRegistration(fid: fid, settings: nepaliWardA);
    await h.registrar.sync(registration);
    h.now = h.now.add(const Duration(days: 1, minutes: 1));

    expect(await h.registrar.sync(registration), isTrue);
  });

  test('a failed registration is tried again next time', () async {
    const registration = DeviceRegistration(fid: fid, settings: nepaliWardA);
    h.status = 500;
    await expectLater(h.registrar.sync(registration), throwsA(isA<ServerException>()));

    h.status = 201;
    expect(await h.registrar.sync(registration), isTrue);
    expect(h.requests, hasLength(2));
  });

  test('unregister posts the FID and forgets the last registration', () async {
    await h.registrar.sync(const DeviceRegistration(fid: fid, settings: nepaliWardA));
    h.status = 204;
    await h.registrar.unregister(fid);

    expect(h.requests.last.url.path, '/api/devices/unregister/');
    expect(h.lastBody(), {'push_id': fid});
    expect(h.store.lastRegistration, isNull);
  });

  test('alert id is read from notification data', () {
    expect(parseAlertId('12'), 12);
    expect(parseAlertId(7), 7);
    expect(parseAlertId(null), isNull);
    expect(parseAlertId('abc'), isNull);
  });
}
