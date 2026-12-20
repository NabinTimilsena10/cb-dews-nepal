import 'dart:io';

import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/core/phone_actions.dart';
import 'package:cb_dews_nepal/features/offline/offline_bundle.dart';
import 'package:cb_dews_nepal/features/offline/offline_content.dart';
import 'package:cb_dews_nepal/features/reports/device_inputs.dart';
import 'package:cb_dews_nepal/features/safety/centres_screen.dart';
import 'package:cb_dews_nepal/features/safety/contacts_screen.dart';
import 'package:cb_dews_nepal/features/safety/guidelines_screen.dart';
import 'package:cb_dews_nepal/features/safety/safety_strings.dart';
import 'package:cb_dews_nepal/features/safety/sos.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../fake_api.dart' show jsonResponse;
import '../offline/bundle_fixture.dart';

/// Records what would have been opened on the phone, instead of opening it.
class FakePhone implements PhoneActions {
  final dialled = <String>[];
  final texts = <String>[];
  final links = <String>[];
  bool works = true;

  @override
  Future<bool> dial(String phone) async => works && (dialled..add(phone)).isNotEmpty;
  @override
  Future<bool> composeSms(String body) async => works && (texts..add(body)).isNotEmpty;
  @override
  Future<bool> openLink(String url) async => (links..add(url)).isNotEmpty;
}

/// [fix] or [failure]; [allowed] = permission already given (fixIfAllowed answers).
class FakeLocation implements LocationProvider {
  FakeLocation({this.fix, this.failure, this.allowed = false});
  GpsFix? fix;
  LocationFailure? failure;
  bool allowed;
  int asked = 0;

  @override
  Future<GpsFix> currentFix() async {
    asked++;
    if (failure != null) throw failure!;
    return fix!;
  }

  @override
  Future<GpsFix?> fixIfAllowed() async => allowed ? fix : null;
  @override
  Future<void> openSettings(LocationProblem problem) async {}
}

const insideWardB = GpsFix(latitude: 28.2201, longitude: 83.9901, accuracyM: 8);

void main() {
  late Directory temp;
  setUp(() async => temp = await Directory.systemTemp.createTemp('safety_test'));
  tearDown(() => temp.delete(recursive: true));

  final noon = DateTime.utc(2026, 12, 20, 6, 15); // 12:00 in Nepal

  /// Content that was downloaded at [noon]; with [offlineNow] the next download fails.
  Future<OfflineContent> loadContent(WidgetTester tester, {bool offlineNow = false, Map<String, Object?>? bundle}) async {
    final json = bundle ?? bundleJson();
    final content = await tester.runAsync(() async {
      await contentWith(BundleServer((_) async => jsonResponse(json)).client(), temp.path, clock: () => noon).start();
      final server = BundleServer(
        offlineNow ? (_) async => throw const SocketException('offline') : (_) async => jsonResponse(json),
      );
      final content = contentWith(server.client(), temp.path, clock: () => noon);
      await content.start();
      return content;
    });
    return content!;
  }

  Future<void> show(WidgetTester tester, Widget screen) async {
    await tester.pumpWidget(MaterialApp(home: screen));
    await tester.pumpAndSettle();
  }

  group('Emergency contacts', () {
    testWidgets('offline: saved numbers with "saved on" date, verified date and source; Call opens the dialer',
        (tester) async {
      final content = await loadContent(tester, offlineNow: true);
      final phone = FakePhone();
      await show(tester, ContactsScreen(content: content, language: AppLanguage.en, phone: phone));

      expect(find.text('No connection. Showing the copy saved on 20 Dec 2026, 12:00 NPT.'), findsOneWidget);
      expect(find.text('Nepal Police'), findsOneWidget);
      expect(find.text('Verified on 20 Dec 2026'), findsWidgets);
      expect(find.textContaining('Ncell emergency services page'), findsWidgets);

      await tester.tap(find.byKey(const Key('call.100')));
      await tester.pump();
      expect(phone.dialled, ['100']);
    });

    testWidgets('online: a plain "Saved on" line; Nepali names and digits', (tester) async {
      final content = await loadContent(tester);
      await show(tester, ContactsScreen(content: content, language: AppLanguage.ne, phone: FakePhone()));

      expect(find.textContaining('मा सुरक्षित गरिएको'), findsOneWidget);
      expect(find.text('नेपाल प्रहरी'), findsOneWidget);
      expect(find.text('१०० मा फोन'), findsOneWidget);
      expect(find.text('२० डिसेम्बर २०२६ मा जाँच गरिएको'), findsWidgets);
    });

    testWidgets('the dialer cannot open: says to dial the number yourself', (tester) async {
      final content = await loadContent(tester);
      await show(tester, ContactsScreen(content: content, language: AppLanguage.en, phone: FakePhone()..works = false));

      await tester.tap(find.byKey(const Key('call.100')));
      await tester.pump();
      expect(find.text('Could not open the phone app. Dial 100 yourself.'), findsOneWidget);
    });
  });

  group('Safety guidelines', () {
    testWidgets('offline: before -> during -> after, prototype note, hazard switch', (tester) async {
      final content = await loadContent(tester, offlineNow: true);
      await show(tester, GuidelinesScreen(content: content, language: AppLanguage.en));

      expect(find.textContaining('saved on 20 Dec 2026'), findsOneWidget);
      expect(find.byKey(const Key('guidelines.prototype')), findsOneWidget);
      final titles = tester.widgetList<Text>(find.descendant(of: find.byType(Card), matching: find.byType(Text))).map((t) => t.data);
      expect(titles.where((t) => !t!.startsWith('Body')), ['Prepare an emergency bag', 'Know your way out', 'Move to higher ground']);

      await tester.tap(find.byKey(const Key('guidelines.hazard.landslide')));
      await tester.pumpAndSettle();
      expect(find.text('Keep away from the slide area'), findsOneWidget);
      expect(find.text('Move to higher ground'), findsNothing);
    });
  });

  group('Evacuation centres', () {
    test('nearest first when the location is known, otherwise my wards first', () {
      final centres = [
        for (final f in (bundleJson()['evacuation_centres'] as Map)['features'] as List)
          EvacuationCentre.fromGeoJsonFeature(f as Map<String, dynamic>),
      ];

      final near = orderCentres(centres, from: const LatLng(28.2201, 83.9901));
      expect(near.map((c) => c.centre.nameEn), ['Demo Centre B', 'Demo Centre A']);
      expect(near.first.metres, lessThan(50));
      expect(near.last.metres, closeTo(2200, 300));

      final mine = orderCentres(centres, myWards: [2]);
      expect(mine.map((c) => c.centre.nameEn), ['Demo Centre B', 'Demo Centre A']);
      expect(mine.first.metres, isNull);
    });

    testWidgets('location already allowed: sorted by distance, never asks', (tester) async {
      final content = await loadContent(tester, offlineNow: true);
      final location = FakeLocation(fix: insideWardB, allowed: true);
      await show(tester, CentresScreen(
        content: content, language: AppLanguage.en, phone: FakePhone(), location: location, wardIds: const [1], showMap: false,
      ));

      expect(find.text('Nearest first (your location stays on this phone)'), findsOneWidget);
      final first = tester.getTopLeft(find.byKey(const Key('centre.2'))).dy;
      expect(first, lessThan(tester.getTopLeft(find.byKey(const Key('centre.1'))).dy));
      expect(find.textContaining('DEMO (not real)'), findsNWidgets(2));
      expect(location.asked, 0); // the permission prompt was never shown
    });

    testWidgets('not allowed: my ward first and a "Sort by distance" button that asks once', (tester) async {
      final content = await loadContent(tester);
      final location = FakeLocation(fix: insideWardB);
      await show(tester, CentresScreen(
        content: content, language: AppLanguage.en, phone: FakePhone(), location: location, wardIds: const [1], showMap: false,
      ));

      expect(tester.getTopLeft(find.byKey(const Key('centre.1'))).dy,
          lessThan(tester.getTopLeft(find.byKey(const Key('centre.2'))).dy));
      expect(find.textContaining('Your ward'), findsOneWidget);

      await tester.tap(find.byKey(const Key('centres.sortByDistance')));
      await tester.pumpAndSettle();
      expect(location.asked, 1);
      expect(tester.getTopLeft(find.byKey(const Key('centre.2'))).dy,
          lessThan(tester.getTopLeft(find.byKey(const Key('centre.1'))).dy));
    });

    testWidgets('real wards: "no verified centres yet" for my ward without one, who verified the others, boundary source',
        (tester) async {
      final content = await loadContent(tester, bundle: bundleJson(
        wards: [
          ward(9, 'Pokhara-9', 83.98, 28.20, 83.99, 28.22, openData: true),
          ward(11, 'Pokhara-11', 83.99, 28.21, 84.02, 28.24, openData: true),
        ],
        centres: [centre(5, 'Checked School', 83.995, 28.22, ward: 11, verifiedBy: 'Ward 11 office (test)')],
      ));
      await show(tester, CentresScreen(
        content: content, language: AppLanguage.en, phone: FakePhone(), location: FakeLocation(), wardIds: const [9, 11], showMap: false,
      ));

      expect(find.byKey(const Key('centres.noVerified.9')), findsOneWidget);
      expect(find.text('Pokhara-9: no verified evacuation centres yet.'), findsOneWidget);
      expect(find.byKey(const Key('centres.noVerified.11')), findsNothing); // it has a verified centre
      expect(find.text('Checked by Ward 11 office (test), Verified on 19 Dec 2026'), findsOneWidget);
      expect(find.textContaining('DEMO'), findsNothing);
      expect(find.text('Ward boundaries: OpenStreetMap (ODbL 1.0 - © OpenStreetMap contributors). '
          'Open data, not an official survey boundary.'), findsOneWidget);
    });

    testWidgets('no centres at all: says no verified centres yet', (tester) async {
      final content = await loadContent(tester, bundle: bundleJson(
        wards: [ward(9, 'Pokhara-9', 83.98, 28.20, 83.99, 28.22, openData: true)],
        centres: const [],
      ));
      await show(tester, CentresScreen(
        content: content, language: AppLanguage.en, phone: FakePhone(), location: FakeLocation(), wardIds: const [9], showMap: false,
      ));
      expect(find.text('No verified evacuation centres yet.'), findsOneWidget);
    });

    testWidgets('a centre with a phone number can be called from its details', (tester) async {
      final content = await loadContent(tester);
      final phone = FakePhone();
      await show(tester, CentresScreen(
        content: content, language: AppLanguage.en, phone: phone, location: FakeLocation(), showMap: false,
      ));

      await tester.tap(find.byKey(const Key('centre.2')));
      await tester.pumpAndSettle();
      expect(find.text('Facilities: Drinking water, toilets'), findsOneWidget);
      await tester.tap(find.byKey(const Key('call.9800000000')));
      await tester.pump();
      expect(phone.dialled, ['9800000000']);
    });
  });

  group('Centres map', () {
    // With the real map: tiles are requested, and in tests every HTTP request fails, just as
    // offline on a phone. A failed tile must be left empty, never reported as an error.
    Future<void> showMap(WidgetTester tester, OfflineContent content) async {
      await tester.pumpWidget(MaterialApp(
        home: CentresScreen(content: content, language: AppLanguage.en, phone: FakePhone(), location: FakeLocation(), wardIds: const [1]),
      ));
      for (var i = 0; i < 10; i++) {
        await tester.pump(const Duration(milliseconds: 100));
      }
    }

    testWidgets('offline: notice on the map, cached-tile layer kept, outlines and markers stand out', (tester) async {
      final content = await loadContent(tester, offlineNow: true);
      await showMap(tester, content);

      final notice = find.byKey(const Key('centres.mapOffline'));
      expect(notice, findsOneWidget);
      expect(find.descendant(of: notice, matching: find.text('Map background needs internet. Centres, wards and the list work offline.')),
          findsOneWidget);
      expect(find.descendant(of: find.byKey(const Key('centres.map')), matching: notice), findsNothing); // over the map, not in it
      expect(tester.getRect(notice).overlaps(tester.getRect(find.byKey(const Key('centres.map')))), isTrue);

      // The tile layer stays, so tiles already viewed (cached) still show; missing ones fail silently.
      final tiles = tester.widget<TileLayer>(find.byType(TileLayer));
      expect((tiles.tileProvider as NetworkTileProvider).silenceExceptions, isTrue);
      expect(tester.widget<FlutterMap>(find.byKey(const Key('centres.map'))).options.backgroundColor, isNot(Colors.transparent));

      final polygons = tester.widget<PolygonLayer>(find.byType(PolygonLayer)).polygons;
      expect(polygons, hasLength(2));
      expect(polygons.map((p) => p.borderStrokeWidth), [3.5, 2]); // my ward (1) stronger, the other still clear
      expect(find.byKey(const Key('centres.marker.1')), findsOneWidget);
      expect(find.byKey(const Key('centres.marker.2')), findsOneWidget);
      // The list still works offline.
      expect(find.byKey(const Key('centre.1')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('online: no notice', (tester) async {
      final content = await loadContent(tester);
      await showMap(tester, content);

      expect(find.byKey(const Key('centres.map')), findsOneWidget);
      expect(find.byKey(const Key('centres.mapOffline')), findsNothing);
      expect(tester.takeException(), isNull);
    });
  });

  group('SOS', () {
    Future<(FakePhone, FakeLocation, BundleServer)> openSos(WidgetTester tester, {LocationFailure? failure}) async {
      // Offline, as in a real emergency: the numbers come from the saved copy.
      final content = await loadContent(tester, offlineNow: true);
      final server = BundleServer((_) async => http.Response('', 500));
      final phone = FakePhone();
      final location = FakeLocation(fix: insideWardB, failure: failure);
      await show(tester, Scaffold(
        appBar: AppBar(leading: SosButton(content: content, language: AppLanguage.en, phone: phone, location: location)),
      ));
      await tester.tap(find.byKey(const Key('sos.button')));
      await tester.pumpAndSettle();
      return (phone, location, server);
    }

    testWidgets('one tap shows big buttons for 100, 102 and 1234 from the contacts data', (tester) async {
      final (phone, _, _) = await openSos(tester);

      expect(find.text('Call 100 · Nepal Police'), findsOneWidget);
      expect(find.text('Call 102 · Ambulance'), findsOneWidget);
      expect(find.text('Call 1234 · Disaster hotline (district emergency operation centre)'), findsOneWidget);
      expect(find.byKey(const Key('call.101')), findsNothing); // only the three SOS numbers
      expect(find.text('These buttons use your own phone. Nothing is sent to CB-DEWS or to the authorities.'), findsOneWidget);

      await tester.tap(find.byKey(const Key('call.102')));
      await tester.pump();
      expect(phone.dialled, ['102']);
    });

    testWidgets('share my location: opens the SMS app with a map link, nothing sent to our server', (tester) async {
      final (phone, location, server) = await openSos(tester);

      await tester.tap(find.byKey(const Key('sos.shareLocation')));
      await tester.pumpAndSettle();

      expect(location.asked, 1);
      expect(phone.texts, hasLength(1));
      expect(phone.texts.single, startsWith('I need help. My location'));
      expect(phone.texts.single, contains('28.22010, 83.99010'));
      expect(phone.texts.single, contains('https://www.openstreetmap.org/?mlat=28.22010&mlon=83.99010'));
      expect(phone.texts.single, contains('accurate to about 8 m'));
      expect(server.requests, 0);
    });

    testWidgets('location refused: says why, no SMS opened', (tester) async {
      final (phone, _, _) = await openSos(tester, failure: const LocationFailure(LocationProblem.deniedForever));

      await tester.tap(find.byKey(const Key('sos.shareLocation')));
      await tester.pumpAndSettle();

      expect(phone.texts, isEmpty);
      expect(find.text('Open settings'), findsOneWidget);
    });
  });

  group('links and texts', () {
    test('tel: keeps digits only; sms: has no recipient and a %-encoded body', () {
      expect(telUri('100').toString(), 'tel:100');
      expect(telUri('061-123 456').toString(), 'tel:061123456');
      expect(smsUri('I need help. 28.2, 83.9 https://x.org/?a=1&b=2').toString(),
          'sms:?body=I%20need%20help.%2028.2%2C%2083.9%20https%3A%2F%2Fx.org%2F%3Fa%3D1%26b%3D2');
    });

    test('the report warning uses the police number from the contacts data', () {
      final police = EmergencyContact.fromJson(contact(1, '100', 'POLICE', 'Nepal Police', 'नेपाल प्रहरी'));
      expect(SafetyStrings(AppLanguage.en).emergencyNote(police),
          'If lives are in danger, call 100 (Nepal Police) first. This report is not an emergency service.');
      expect(SafetyStrings(AppLanguage.ne).emergencyNote(police), startsWith('जीवन खतरामा छ भने पहिले १०० (नेपाल प्रहरी)'));
      expect(SafetyStrings(AppLanguage.en).emergencyNote(null), startsWith('If lives are in danger, call the emergency services first.'));
    });

    test('Nepali SMS keeps the coordinates and link in ASCII digits', () {
      final body = SafetyStrings(AppLanguage.ne).smsBody(latitude: 28.2, longitude: 83.9, accuracyM: 12, at: noon);
      expect(body, startsWith('मलाई सहयोग चाहिन्छ।'));
      expect(body, contains('28.20000, 83.90000'));
      expect(body, contains('१२:०० बजे')); // 06:15 UTC = 12:00 in Nepal
    });
  });
}
