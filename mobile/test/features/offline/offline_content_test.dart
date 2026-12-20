import 'dart:convert';
import 'dart:io';

import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/features/offline/offline_bundle.dart';
import 'package:cb_dews_nepal/features/offline/offline_content.dart';
import 'package:cb_dews_nepal/features/offline/offline_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

import '../../fake_api.dart' show jsonResponse;
import 'bundle_fixture.dart';

/// The offline bundle: downloaded, saved on the phone, and shown with no connection.
void main() {
  late Directory temp;
  setUp(() async => temp = await Directory.systemTemp.createTemp('offline_test'));
  tearDown(() => temp.delete(recursive: true));

  final noon = DateTime.utc(2026, 12, 20, 6, 15);
  Future<http.Response> offline(http.Request _) async => throw const SocketException('no network');

  group('OfflineBundle', () {
    test('reads the server JSON: contacts with sources, guidelines, ward shapes, centres', () {
      final bundle = OfflineBundle.fromJson(jsonDecode(jsonEncode(bundleJson())));

      expect(bundle.version, 'v1');
      expect(bundle.contacts.map((c) => c.phone), ['100', '102', '101', '1234', '103', '104']);
      final police = bundle.national(ContactCategory.police)!;
      expect(police.nameNe, 'नेपाल प्रहरी');
      expect(police.sourceUrl, ncell);
      expect(police.verifiedOn, DateTime(2026, 12, 20));
      expect(bundle.national(ContactCategory.disaster)!.phone, '1234');
      expect(bundle.guidelines, hasLength(4));
      expect(bundle.guidelines.first.isPrototype, isTrue);
      expect(bundle.wards.first.rings.first, hasLength(5));
      expect(bundle.wards.first.rings.first.first.latitude, 28.200); // [lng, lat] read the right way round
      expect(bundle.centres.last.location.longitude, 83.990);
      expect(bundle.centres.last.isSimulated, isTrue);
    });

    test('a broken answer is a DataFormatException', () {
      expect(() => OfflineBundle.fromJson({'version': 'x'}), throwsA(isA<DataFormatException>()));
      expect(() => OfflineBundle.fromJson([]), throwsA(isA<DataFormatException>()));
    });
  });

  group('OfflineStore', () {
    test('saves and loads the bundle with the time it was saved', () async {
      final store = OfflineStore(File('${temp.path}/offline_bundle.json'));
      await store.save(bundleJson(), noon);

      final saved = await store.load();

      expect(saved!.savedAt, noon);
      expect(saved.bundle.contacts, hasLength(6));
      expect(File('${temp.path}/offline_bundle.json.tmp').existsSync(), isFalse); // renamed into place
    });

    test('nothing saved, or a damaged file: null (not a crash)', () async {
      final store = OfflineStore(File('${temp.path}/offline_bundle.json'));
      expect(await store.load(), isNull);

      await File('${temp.path}/offline_bundle.json').writeAsString('{"saved_at": "2026-12-20", "bund');
      expect(await store.load(), isNull);
    });
  });

  group('OfflineContent', () {
    test('online: downloads, saves on the phone, shows it as fresh', () async {
      final server = BundleServer((_) async => jsonResponse(bundleJson()));
      final content = contentWith(server.client(), temp.path, clock: () => noon);

      await content.start();

      expect(content.origin, ContentOrigin.fresh);
      expect(content.savedAt, noon);
      expect(content.lastError, isNull);
      expect(content.guidelines, hasLength(4));
      final onPhone = await OfflineStore(File('${temp.path}/offline_bundle.json')).load();
      expect(onPhone!.bundle.version, 'v1');
    });

    test('offline after a download: the saved copy and its date are shown', () async {
      final online = BundleServer((_) async => jsonResponse(bundleJson()));
      await contentWith(online.client(), temp.path, clock: () => noon).start();

      // The app is started again later, with no connection.
      final content = contentWith(BundleServer(offline).client(), temp.path);
      await content.start();

      expect(content.origin, ContentOrigin.saved);
      expect(content.savedAt, noon);
      expect(content.lastError, isA<NetworkException>());
      expect(content.contacts, hasLength(6));
      expect(content.guidelines, hasLength(4));
      expect(content.centres, hasLength(2));
      expect(content.wards, hasLength(2));
    });

    test('offline and never downloaded: the built-in national numbers, with their sources', () async {
      final content = contentWith(BundleServer(offline).client(), temp.path);

      await content.start();

      expect(content.origin, ContentOrigin.builtIn);
      expect(content.savedAt, isNull);
      expect({for (final c in content.contacts) c.phone}, {'100', '101', '102', '103', '104', '1234'});
      expect(content.contacts.every((c) => c.sourceName.isNotEmpty && c.sourceUrl.startsWith('https://')), isTrue);
      expect(content.national(ContactCategory.police)!.phone, '100');
      expect(content.national(ContactCategory.ambulance)!.phone, '102');
      expect(content.national(ContactCategory.disaster)!.phone, '1234');
      expect(content.guidelines, isEmpty);
    });

    test('a broken answer from the server never replaces the saved copy', () async {
      await contentWith(BundleServer((_) async => jsonResponse(bundleJson())).client(), temp.path, clock: () => noon).start();

      final content = contentWith(BundleServer((_) async => jsonResponse({'version': 'broken'})).client(), temp.path);
      await content.start();

      expect(content.origin, ContentOrigin.saved);
      expect(content.lastError, isA<DataFormatException>());
      expect((await OfflineStore(File('${temp.path}/offline_bundle.json')).load())!.bundle.version, 'v1');
    });

    test('back online: refresh replaces the saved copy', () async {
      final server = BundleServer(offline);
      final content = contentWith(server.client(), temp.path, clock: () => noon);
      await content.start();
      expect(content.origin, ContentOrigin.builtIn);

      server.handler = (_) async => jsonResponse(bundleJson(version: 'v2'));
      await content.refresh();

      expect(content.origin, ContentOrigin.fresh);
      expect(content.bundle!.version, 'v2');
      expect(content.lastError, isNull);
    });

    test('refreshes at the same time share one download', () async {
      final server = BundleServer((_) async => jsonResponse(bundleJson()));
      final content = contentWith(server.client(), temp.path);

      await Future.wait([content.refresh(), content.refresh(), content.refresh()]);

      expect(server.requests, 1);
    });
  });

  test('the built-in asset has exactly the verified national numbers', () async {
    final json = jsonDecode(await File('assets/offline/built_in_contacts.json').readAsString()) as Map<String, dynamic>;
    final contacts = [for (final c in json['contacts'] as List) EmergencyContact.fromJson(c as Map<String, dynamic>)];

    expect({for (final c in contacts) c.phone: c.sourceName}, {
      '100': 'Ncell emergency services page',
      '101': 'Ncell emergency services page',
      '102': 'Ncell emergency services page',
      '103': 'Ncell emergency services page',
      '104': 'Ncell emergency services page',
      '1234': 'Ministry of Home Affairs, reported by Republica',
    });
    expect(contacts.every((c) => c.wardId == null && c.verifiedOn == DateTime(2026, 12, 20)), isTrue);
  });
}
