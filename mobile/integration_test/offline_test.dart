// On-phone test: the Safety, Contacts and Centres screens and SOS work with NO connection,
// from the bundle the app saved while it was online.
//
// It runs against the real backend (http://localhost:8000 through "adb reverse tcp:8000 tcp:8000")
// and needs someone (a script, or you) to cut the network when it asks:
//   1. online: the app downloads the offline bundle and saves it on the phone;
//   2. the test prints  OFFLINE_TEST: CUT THE NETWORK NOW  and waits until the server can no
//      longer be reached. Cut it with:
//        adb reverse --remove tcp:8000
//        adb shell svc wifi disable ; adb shell svc data disable
//   3. the app is started again from scratch, and every screen must show the saved copy
//      with "No connection. Showing the copy saved on <date>";
//   4. the test prints  OFFLINE_TEST: RESTORE THE NETWORK NOW  (undo step 2).
//
//   flutter test integration_test/offline_test.dart -d <device> --no-uninstall
// (--no-uninstall keeps the installed app, its push ID and settings; the test restores the
// language and ward settings it changes.)
//
// The dialer and SMS app are replaced by a recorder, so nothing is really called or sent.
import 'dart:io';

import 'package:cb_dews_nepal/bootstrap.dart';
import 'package:cb_dews_nepal/core/phone_actions.dart';
import 'package:cb_dews_nepal/features/reports/device_inputs.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:path_provider/path_provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Records what would have been opened on the phone.
class RecordingPhone implements PhoneActions {
  final dialled = <String>[];
  final texts = <String>[];

  @override
  Future<bool> dial(String phone) async => (dialled..add(phone)).isNotEmpty;
  @override
  Future<bool> composeSms(String body) async => (texts..add(body)).isNotEmpty;
  @override
  Future<bool> openLink(String url) async => true;
}

/// Inside Demo Ward A (a SIMULATED TEST ward, hidden from the public: the app is built with
/// includeTestWards so it can still use it, like e2e_check).
class FakeGps implements LocationProvider {
  @override
  Future<GpsFix> currentFix() async => const GpsFix(latitude: 28.2051, longitude: 83.9752, accuracyM: 6);
  @override
  Future<GpsFix?> fixIfAllowed() => currentFix();
  @override
  Future<void> openSettings(LocationProblem problem) async {}
}

Future<void> pumpUntil(WidgetTester tester, Finder finder, {Duration timeout = const Duration(seconds: 30)}) async {
  final end = DateTime.now().add(timeout);
  while (DateTime.now().isBefore(end)) {
    await tester.pump(const Duration(milliseconds: 200));
    if (finder.evaluate().isNotEmpty) return;
  }
  throw TestFailure('Timed out after $timeout waiting for $finder');
}

Future<void> openTab(WidgetTester tester, String tab) async {
  await tester.tap(find.byKey(Key('tab.$tab')));
  for (var i = 0; i < 5; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}

/// True if the backend answers (through adb reverse).
Future<bool> serverReachable() async {
  final client = HttpClient()..connectionTimeout = const Duration(seconds: 3);
  try {
    final request = await client.getUrl(Uri.parse('http://localhost:8000/api/health/'));
    final response = await request.close().timeout(const Duration(seconds: 5));
    await response.drain<void>();
    return response.statusCode == 200;
  } on Object {
    return false;
  } finally {
    client.close(force: true);
  }
}

String statusText(WidgetTester tester) =>
    tester.widgetList<Text>(find.byKey(const Key('offline.statusText'))).map((t) => t.data).join(' | ');

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  // A tap that would miss its widget fails at once instead of a confusing error later.
  WidgetController.hitTestWarningShouldBeFatal = true;

  testWidgets('saved while online, then every safety screen and SOS work offline', (tester) async {
    // Start with nothing saved, the app in English, subscribed to Demo Ward A (id 1).
    final saved = File('${(await getApplicationSupportDirectory()).path}/offline_bundle.json');
    if (await saved.exists()) await saved.delete();
    final prefs = await SharedPreferences.getInstance();
    // Put the phone owner's own settings back afterwards (run with --no-uninstall).
    final ownLanguage = prefs.getString('settings.language');
    final ownWards = prefs.getStringList('settings.ward_ids');
    addTearDown(() async {
      ownLanguage == null ? await prefs.remove('settings.language') : await prefs.setString('settings.language', ownLanguage);
      ownWards == null ? await prefs.remove('settings.ward_ids') : await prefs.setStringList('settings.ward_ids', ownWards);
    });
    await prefs.setString('settings.language', 'en');
    await prefs.setStringList('settings.ward_ids', ['1']);
    await prefs.setBool('push.permission_explained', true);

    // --- 1. Online: download and save ---
    expect(await serverReachable(), isTrue, reason: 'run "adb reverse tcp:8000 tcp:8000" and start the backend');
    runApp(await buildApp(location: FakeGps(), phone: RecordingPhone(), includeTestWards: true));
    await tester.pump(const Duration(seconds: 1));
    await openTab(tester, 'contacts');
    await pumpUntil(tester, find.textContaining('Saved on'));
    expect(await saved.exists(), isTrue, reason: 'the bundle is saved on the phone');
    debugPrint('OFFLINE_TEST online status: ${statusText(tester)}');

    // --- 2. Cut the network ---
    debugPrint('OFFLINE_TEST: CUT THE NETWORK NOW');
    final deadline = DateTime.now().add(const Duration(minutes: 3));
    while (await serverReachable()) {
      if (DateTime.now().isAfter(deadline)) fail('The network was not cut within 3 minutes.');
      await tester.runAsync(() => Future<void>.delayed(const Duration(seconds: 2)));
    }
    debugPrint('OFFLINE_TEST: server unreachable, restarting the app');

    // --- 3. Start the app again with no connection ---
    final phone = RecordingPhone();
    // A new key: a brand-new app, as after closing and reopening it (no state kept).
    runApp(KeyedSubtree(key: UniqueKey(), child: await buildApp(location: FakeGps(), phone: phone, includeTestWards: true)));
    await tester.pump(const Duration(seconds: 1));

    await openTab(tester, 'contacts');
    await pumpUntil(tester, find.textContaining('No connection. Showing the copy saved on'), timeout: const Duration(seconds: 40));
    debugPrint('OFFLINE_TEST offline status: ${statusText(tester)}');
    for (final number in ['100', '101', '102', '103', '104', '1234']) {
      await tester.scrollUntilVisible(find.byKey(Key('call.$number')), 200, scrollable: find.byType(Scrollable).last);
      expect(find.byKey(Key('call.$number')), findsOneWidget);
    }
    expect(find.textContaining('Verified on 20 Dec 2026'), findsWidgets);
    await tester.ensureVisible(find.byKey(const Key('call.1234')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('call.1234')));
    await tester.pump();
    expect(phone.dialled, ['1234']);

    await openTab(tester, 'safety');
    expect(find.textContaining('No connection. Showing the copy saved on'), findsWidgets);
    expect(find.text('Know your risk and your way out'), findsOneWidget); // seeded flood guidance
    expect(find.byKey(const Key('guidelines.prototype')), findsOneWidget);
    await tester.tap(find.byKey(const Key('guidelines.hazard.landslide')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Learn the warning signs'), findsOneWidget);

    await openTab(tester, 'centres');
    await pumpUntil(tester, find.text('Demo Evacuation Centre A (not real)'));
    expect(find.text('Nearest first (your location stays on this phone)'), findsOneWidget);
    expect(find.text('Map background needs internet. Centres, wards and the list work offline.'), findsOneWidget);

    await tester.tap(find.byKey(const Key('sos.button')).hitTestable());
    await pumpUntil(tester, find.byKey(const Key('sos.sheet')));
    expect(find.text('Call 100 · Nepal Police'), findsOneWidget);
    expect(find.text('Call 102 · Ambulance'), findsOneWidget);
    expect(find.textContaining('Call 1234 · Disaster hotline'), findsOneWidget);
    await tester.tap(find.byKey(const Key('sos.shareLocation')));
    await pumpUntil(tester, find.text('Share my location by SMS'));
    expect(phone.texts.single, contains('https://www.openstreetmap.org/?mlat=28.20510&mlon=83.97520'));
    debugPrint('OFFLINE_TEST: all offline checks passed');

    // --- 4. Done ---
    debugPrint('OFFLINE_TEST: RESTORE THE NETWORK NOW');
  });
}
