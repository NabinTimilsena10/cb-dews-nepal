import 'dart:io';

import 'package:cb_dews_nepal/app.dart';
import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/reports/device_inputs.dart';
import 'package:cb_dews_nepal/features/reports/outbox.dart';
import 'package:cb_dews_nepal/features/reports/outbox_sender.dart';
import 'package:cb_dews_nepal/features/reports/photo_processor.dart';
import 'package:cb_dews_nepal/features/reports/reporting_services.dart';
import 'package:cb_dews_nepal/features/reports/reports_repository.dart';
import 'package:cb_dews_nepal/features/settings/settings_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fake_api.dart';
import 'fakes.dart';
import 'features/reports/outbox_test.dart' show draft;

/// Logging out with reports still waiting on the phone: the user chooses to keep them for
/// their own next login, or to delete them. Either way they are never sent as someone else.
void main() {
  late Directory temp;
  setUp(() async => temp = await Directory.systemTemp.createTemp('logout_test'));
  tearDown(() => temp.delete(recursive: true));

  /// The app, logged in as account 7, with two waiting reports of account 7 and one of
  /// account 8 (who used the same phone before). Sending always fails (no network).
  Future<(OutboxSender, FakeServer)> openApp(WidgetTester tester) async {
    final server = FakeServer((_) async => json({}));
    final (session, _) = (await tester.runAsync(() => loggedInSession(server)))!;
    final prefs = await SharedPreferences.getInstance();
    final settings = SettingsStore(prefs);
    await settings.save(const UserSettings(language: AppLanguage.en, wardIds: [1]));

    final sender = OutboxSender(
      outbox: Outbox(temp),
      currentUserId: () => session.user?.id,
      retryEvery: const Duration(days: 1),
      submitReport: (d, photos, {required ownerId}) async => throw const NetworkException('offline'),
    );
    await tester.runAsync(() async {
      final outbox = Outbox(temp);
      await outbox.add(draft('mine-1'), [], ownerId: 7);
      await outbox.add(draft('mine-2'), [], ownerId: 7);
      await outbox.add(draft('theirs'), [], ownerId: 8);
      await sender.start();
    });

    await tester.pumpWidget(CbDewsApp(
      alertsRepository: repoWith((req) async => jsonResponse(req.url.path == '/api/wards/' ? wardsGeoJson : [])),
      settingsStore: settings,
      reporting: ReportingServices(
        auth: session,
        repository: ReportsRepository(server.client(), session),
        sender: sender,
        location: _NoLocation(),
        photos: _NoPhotos(),
        processor: PhotoProcessor(NativeImageCodec()),
        showMap: false,
      ),
    ));
    await tester.pumpAndSettle();
    return (sender, server);
  }

  Future<void> chooseLogout(WidgetTester tester) async {
    await tester.tap(find.byKey(const Key('home.account')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('menu.logout')));
    await tester.pumpAndSettle();
  }

  /// Real file I/O and the logout request: give them real time until [done].
  Future<void> until(WidgetTester tester, bool Function() done) async {
    for (var i = 0; i < 100 && !done(); i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
      await tester.pump(const Duration(milliseconds: 50));
    }
    await tester.pumpAndSettle();
  }

  bool loggedOut() => find.text('Logged out.').evaluate().isNotEmpty || find.byKey(const Key('menu.login')).evaluate().isNotEmpty;

  testWidgets('the badge counts only this account\'s waiting reports', (tester) async {
    await openApp(tester);
    final badge = tester.widget<Badge>(find.descendant(of: find.byKey(const Key('home.account')), matching: find.byType(Badge)));
    expect((badge.label! as Text).data, '2');
  });

  testWidgets('keep: logged out, reports stay on the phone for this account, nothing shown to others', (tester) async {
    final (sender, _) = await openApp(tester);
    await chooseLogout(tester);
    expect(find.textContaining('2 report(s) are still waiting'), findsOneWidget);
    expect(find.textContaining('never sent from another account'), findsOneWidget);

    await tester.tap(find.byKey(const Key('logout.keep')));
    await until(tester, () => sender.entries.isEmpty);

    expect(sender.entries, isEmpty); // logged out: nothing listed or sent
    final onPhone = await tester.runAsync(() => Outbox(temp).list());
    expect({for (final e in onPhone!) e.id: e.ownerId}, {'mine-1': 7, 'mine-2': 7, 'theirs': 8});
  });

  testWidgets("delete: this account's reports are deleted, another account's are left alone", (tester) async {
    final (sender, _) = await openApp(tester);
    await chooseLogout(tester);
    await tester.tap(find.byKey(const Key('logout.delete')));
    await until(tester, () => sender.entries.isEmpty);

    final onPhone = await tester.runAsync(() => Outbox(temp).list());
    expect([for (final e in onPhone!) e.id], ['theirs']);
  });

  testWidgets('cancel: still logged in, nothing deleted', (tester) async {
    final (sender, server) = await openApp(tester);
    await chooseLogout(tester);
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();

    expect(loggedOut(), isFalse);
    expect(server.requests.where((r) => r.url.path == '/api/auth/logout/'), isEmpty);
    expect(sender.entries, hasLength(2));
  });
}

class _NoLocation implements LocationProvider {
  @override
  noSuchMethod(Invocation invocation) => throw UnimplementedError();
}

class _NoPhotos implements PhotoSource {
  @override
  noSuchMethod(Invocation invocation) => throw UnimplementedError();
}
