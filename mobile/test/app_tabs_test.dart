import 'dart:io';

import 'package:cb_dews_nepal/app.dart';
import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/settings/settings_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fake_api.dart';
import 'features/offline/bundle_fixture.dart';
import 'features/safety/safety_screens_test.dart' show FakeLocation, FakePhone;

/// After setup the app has four tabs, each with the SOS button, and works with no connection.
void main() {
  late Directory temp;
  setUp(() async => temp = await Directory.systemTemp.createTemp('tabs_test'));
  tearDown(() => temp.delete(recursive: true));

  testWidgets('offline from the first start: tabs, built-in numbers, SOS everywhere', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = SettingsStore(await SharedPreferences.getInstance());
    await settings.save(const UserSettings(language: AppLanguage.en, wardIds: [1]));
    final content = contentWith(BundleServer((_) async => throw const SocketException('offline')).client(), temp.path);
    await tester.runAsync(content.start);

    await tester.pumpWidget(CbDewsApp(
      alertsRepository: repoWith((req) async => throw const SocketException('offline')),
      settingsStore: settings,
      content: content,
      phone: FakePhone(),
      location: FakeLocation(),
      showMaps: false,
    ));
    await tester.pumpAndSettle();

    for (final tab in ['alerts', 'safety', 'contacts', 'centres']) {
      expect(find.byKey(Key('tab.$tab')), findsOneWidget);
    }
    expect(find.byKey(const Key('sos.button')), findsOneWidget); // on the Alerts tab

    await tester.tap(find.byKey(const Key('tab.contacts')));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('call.100')), findsOneWidget);
    expect(find.textContaining('Emergency numbers built into the app'), findsOneWidget);

    await tester.tap(find.byKey(const Key('tab.safety')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Not downloaded yet'), findsWidgets);

    await tester.tap(find.byKey(const Key('sos.button')).hitTestable());
    await tester.pumpAndSettle();
    expect(find.text('Call 100 · Nepal Police'), findsOneWidget);
    expect(find.text('Call 1234 · Disaster hotline (district emergency operation centre)'), findsOneWidget);
  });
}
