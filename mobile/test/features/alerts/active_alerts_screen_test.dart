import 'dart:async';

import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/alerts/active_alerts_screen.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:material_ui/material_ui.dart';

import '../../fake_api.dart';
import '../../fixtures.dart';

/// A fake server for the screen. Records every alerts request; while [hold] is set,
/// alerts requests wait until it completes (to test triggers that happen at once).
class FakeServer {
  final requests = <Uri>[];
  List<Object> alerts = [];
  Completer<void>? hold;

  Future<http.Response> handle(http.Request req) async {
    if (req.url.path == '/api/wards/') return jsonResponse(wardsGeoJson);
    requests.add(req.url);
    await hold?.future;
    return jsonResponse(alerts);
  }
}

Future<void> pumpScreen(WidgetTester tester, FakeServer server, {RefreshSignal? signal}) async {
  await tester.pumpWidget(MaterialApp(
    home: ActiveAlertsScreen(
      repository: repoWith(server.handle),
      language: AppLanguage.en,
      wardIds: const [1],
      refreshSignal: signal,
      onLanguageChanged: (_) {},
    ),
  ));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('by default shows My wards: filtered request and my-wards empty message', (tester) async {
    final server = FakeServer();
    await pumpScreen(tester, server);

    expect(server.requests.single.queryParameters, {'ward': '1'});
    expect(find.text('No active alerts for your wards'), findsOneWidget);
  });

  testWidgets('All wards: request without a ward filter and the general empty message', (tester) async {
    final server = FakeServer();
    await pumpScreen(tester, server);

    await tester.tap(find.text('All wards'));
    await tester.pumpAndSettle();

    expect(server.requests.last.queryParameters, isEmpty);
    expect(find.text('No active alerts'), findsOneWidget);
  });

  testWidgets('shows alerts returned for my wards', (tester) async {
    final server = FakeServer()..alerts = [simulatedAlertJson()];
    await pumpScreen(tester, server);

    expect(find.textContaining('Flood alert for Demo Ward A'), findsOneWidget);
  });

  testWidgets('a refresh signal reloads the list without pulling down', (tester) async {
    final signal = RefreshSignal();
    final server = FakeServer();
    await pumpScreen(tester, server, signal: signal);
    expect(find.text('No active alerts for your wards'), findsOneWidget);

    server.alerts = [simulatedAlertJson()]; // a new alert was published
    signal.request();
    await tester.pumpAndSettle();

    expect(server.requests, hasLength(2));
    expect(find.textContaining('Flood alert for Demo Ward A'), findsOneWidget);
  });

  testWidgets('triggers at the same time share one request', (tester) async {
    final signal = RefreshSignal();
    final server = FakeServer();
    await pumpScreen(tester, server, signal: signal);
    expect(server.requests, hasLength(1)); // the first load

    server.hold = Completer<void>();
    signal.request(); // push arrived
    signal.request(); // notification tapped
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed); // app resumed
    await tester.pump();

    expect(server.requests, hasLength(2)); // one more, not three
    server.hold!.complete();
    await tester.pumpAndSettle();
    expect(server.requests, hasLength(2));
  });

  testWidgets('coming back to the foreground reloads the list', (tester) async {
    final server = FakeServer();
    await pumpScreen(tester, server);

    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await tester.pumpAndSettle();

    expect(server.requests, hasLength(2));
  });

  testWidgets('changing wards in settings reloads My wards for the new wards', (tester) async {
    final server = FakeServer();
    Widget screen(List<int> wardIds) => MaterialApp(
          home: ActiveAlertsScreen(
            repository: repoWith(server.handle),
            language: AppLanguage.en,
            wardIds: wardIds,
            onLanguageChanged: (_) {},
          ),
        );
    await tester.pumpWidget(screen(const [1]));
    await tester.pumpAndSettle();

    await tester.pumpWidget(screen(const [2]));
    await tester.pumpAndSettle();

    expect(server.requests.last.queryParameters, {'ward': '2'});
  });
}
