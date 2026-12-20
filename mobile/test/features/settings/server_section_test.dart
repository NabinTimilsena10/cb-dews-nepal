import 'dart:io';

import 'package:cb_dews_nepal/core/api_client.dart';
import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/core/server_address.dart';
import 'package:cb_dews_nepal/features/alerts/alerts_repository.dart';
import 'package:cb_dews_nepal/features/settings/server_settings.dart';
import 'package:cb_dews_nepal/features/settings/server_strings.dart';
import 'package:cb_dews_nepal/features/settings/settings_store.dart';
import 'package:cb_dews_nepal/features/settings/setup_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../fake_api.dart';

const s = ServerStrings(AppLanguage.ne); // first launch is in Nepali
const lanDemo = ServerAddressPolicy(allowLanHttp: true, allowLocalhostHttp: true);

/// The first-launch setup screen of a LAN demo phone. Nothing answers on localhost (the
/// default); the laptop at 192.168.1.95 is a working CB-DEWS server.
Future<(ServerSettings, List<String>)> showSetup(
  WidgetTester tester, {
  bool isLanDemo = true,
  String? scanned,
  Size size = const Size(600, 1800), // tall, so the whole screen fits
}) async {
  SharedPreferences.setMockInitialValues({});
  final store = await SettingsStore.open();
  final scans = <String>[];
  final client = MockClient((request) async {
    if (request.url.host != '192.168.1.95') throw const SocketException('Connection refused');
    return switch (request.url.path) {
      '/api/health/' => jsonResponse({'status': 'ok'}),
      '/api/wards/' => jsonResponse(wardsGeoJson),
      _ => jsonResponse({}, 404),
    };
  });
  final api = ApiClient(baseUrl: 'http://localhost:8000', httpClient: client);
  final server = ServerSettings(
    api: api,
    store: store,
    policy: lanDemo,
    defaultAddress: 'http://localhost:8000',
    isLanDemo: isLanDemo,
    newHttpClient: () => client,
  );
  tester.view.devicePixelRatio = 1;
  tester.view.physicalSize = size;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(
    home: SetupScreen(
      repository: AlertsRepository(api), // the same ApiClient the server setting changes
      onSaved: (_) {},
      server: server,
      scanner: (context, language) async {
        scans.add('scan');
        return scanned;
      },
    ),
  ));
  await tester.pumpAndSettle();
  return (server, scans);
}

/// Scrolls the setup list until [finder] is built and on screen (the list is built lazily).
Future<void> scrollTo(WidgetTester tester, Finder finder) async {
  await tester.scrollUntilVisible(finder, 200, scrollable: find.byType(Scrollable).first);
  await tester.pumpAndSettle();
}

Future<void> openAdvanced(WidgetTester tester) async {
  await scrollTo(tester, find.byKey(const Key('settings.advanced')));
  await tester.tap(find.text(s.advanced));
  await tester.pumpAndSettle();
}

Future<void> tapKey(WidgetTester tester, String key) async {
  await scrollTo(tester, find.byKey(Key(key)));
  await tester.tap(find.byKey(Key(key)));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('first launch: cannot reach the default server, scan the QR code, use it, wards load',
      (tester) async {
    final (server, scans) = await showSetup(tester, scanned: 'http://192.168.1.95');

    // No server on localhost: the error, and where to fix it.
    expect(find.byKey(const Key('setup.serverHint')), findsOneWidget);
    expect(find.text('Demo Ward A'), findsNothing);

    await openAdvanced(tester);
    expect(find.text(s.inUse('http://localhost:8000')), findsOneWidget);

    // Nothing to switch to before a successful test.
    expect(find.byKey(const Key('server.apply')), findsNothing);

    // Scanning fills in the address and tests it at once; the next step is spelled out.
    await tapKey(tester, 'server.scan');
    expect(scans, hasLength(1));
    expect(find.text('http://192.168.1.95'), findsOneWidget); // in the field
    expect(find.byKey(const Key('server.connected')), findsOneWidget);
    expect(find.text(s.connectedTapUse), findsOneWidget);
    expect(server.current, 'http://localhost:8000'); // tested, not switched yet

    await tapKey(tester, 'server.apply');
    expect(server.current, 'http://192.168.1.95');
    expect(find.text(s.inUse('http://192.168.1.95')), findsOneWidget);
    expect(find.text(s.saved('http://192.168.1.95')), findsOneWidget);
    expect(find.byKey(const Key('server.connected')), findsNothing); // done: the box goes away
    // The wards now come from the laptop, without pressing anything else.
    expect(find.byKey(const Key('setup.serverHint')), findsNothing);
    expect(find.text('डेमो वडा A'), findsOneWidget);
    // And it can go back to the default.
    expect(find.byKey(const Key('server.default')), findsOneWidget);
  });

  testWidgets('typing a different address after a successful test hides "Use this address"', (tester) async {
    await showSetup(tester);
    await openAdvanced(tester);

    await tester.enterText(find.byKey(const Key('server.field')), '192.168.1.95');
    await tapKey(tester, 'server.test');
    expect(find.byKey(const Key('server.apply')), findsOneWidget);

    await tester.enterText(find.byKey(const Key('server.field')), '192.168.1.96');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('server.apply')), findsNothing); // must be tested again
    expect(find.text(s.connectedTapUse), findsNothing);

    // The same address written differently still counts as tested.
    await tester.enterText(find.byKey(const Key('server.field')), '192.168.1.95');
    await tapKey(tester, 'server.test');
    await tester.enterText(find.byKey(const Key('server.field')), 'http://192.168.1.95/');
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('server.apply')), findsOneWidget);
  });

  testWidgets('testing the server already in use says so, with nothing to switch', (tester) async {
    final (server, _) = await showSetup(tester, scanned: 'http://192.168.1.95');
    await openAdvanced(tester);
    await tapKey(tester, 'server.scan');
    await tapKey(tester, 'server.apply');
    expect(server.current, 'http://192.168.1.95');

    await tapKey(tester, 'server.test');
    expect(find.text(s.alreadyInUse), findsOneWidget);
    expect(find.byKey(const Key('server.apply')), findsNothing);
  });

  testWidgets('after switching, the screen scrolls back up to the reloaded ward list', (tester) async {
    await showSetup(tester, scanned: 'http://192.168.1.95', size: const Size(400, 700)); // a small phone
    await openAdvanced(tester);
    await tapKey(tester, 'server.scan');
    final list = tester.state<ScrollableState>(find.byType(Scrollable).first);
    expect(list.position.pixels, greaterThan(0)); // scrolled down to the Advanced section

    await tapKey(tester, 'server.apply');
    expect(list.position.pixels, 0);
    expect(find.text('डेमो वडा A').hitTestable(), findsOneWidget); // on screen
  });

  testWidgets('Test connection explains a refused address without contacting it', (tester) async {
    await showSetup(tester);
    await openAdvanced(tester);

    await tester.enterText(find.byKey(const Key('server.field')), 'http://8.8.8.8');
    await tapKey(tester, 'server.test');
    expect(find.text(s.problem(AddressProblem.httpOnlyOnLocalNetwork)), findsOneWidget);
  });

  testWidgets('Test connection: an address where nothing answers', (tester) async {
    await showSetup(tester);
    await openAdvanced(tester);

    await tester.enterText(find.byKey(const Key('server.field')), '192.168.1.50');
    await tapKey(tester, 'server.test');
    expect(find.text(s.result(const ConnectionResult(ConnectionOutcome.unreachable))), findsOneWidget);
  });

  testWidgets('the LAN demo build is labelled in Settings', (tester) async {
    await showSetup(tester, isLanDemo: true);
    expect(find.byKey(const Key('settings.lanDemoLabel')), findsOneWidget);
  });

  testWidgets('the standard build has no LAN demo label', (tester) async {
    await showSetup(tester, isLanDemo: false);
    expect(find.byKey(const Key('settings.lanDemoLabel')), findsNothing);
    expect(find.byKey(const Key('settings.advanced')), findsOneWidget);
  });
}
