import 'dart:io';

import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/alerts/active_alerts_screen.dart';
import 'package:cb_dews_nepal/features/risk/current_risk.dart';
import 'package:cb_dews_nepal/features/risk/risk_card.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:material_ui/material_ui.dart';

import '../../fake_api.dart';
import 'risk_fixture.dart';

/// What the risk card at the top of the Alerts tab shows: colour + icon + text for each
/// level, UNKNOWN never looking safe, DEMO data labelled, and the saved copy offline.
void main() {
  final now = DateTime.utc(2026, 12, 20, 6, 0); // 11:45 NPT
  final recent = now.subtract(const Duration(minutes: 10));

  Future<CurrentRisk> pumpCard(
    WidgetTester tester,
    Future<http.Response> Function(http.Request) server, {
    MemoryRiskStore? store,
    List<int> wardIds = const [1],
    AppLanguage language = AppLanguage.en,
  }) async {
    final risk = riskWith(apiWith(server), store ?? MemoryRiskStore(), clock: () => now);
    await tester.pumpWidget(MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(
          child: RiskCard(risk: risk, language: language, wardIds: wardIds, clock: () => now),
        ),
      ),
    ));
    await risk.start();
    await tester.pumpAndSettle();
    return risk;
  }

  Future<http.Response> Function(http.Request) answering(List<Map<String, Object?>> rows) =>
      (_) async => jsonResponse(riskJson(rows, lastUpdated: recent));
  Future<http.Response> offline(http.Request _) async => throw const SocketException('no network');

  testWidgets('HIGH flood, LOW landslide: the ward bar is HIGH, each row has icon + text', (tester) async {
    await pumpCard(tester, answering([
      riskRow(level: 'HIGH', assessedAt: recent),
      riskRow(hazard: 'LANDSLIDE', level: 'LOW', assessedAt: recent),
    ]));

    expect(find.text('Risk from rainfall now'), findsOneWidget);
    expect(find.byKey(const Key('risk.ward.1.overall.high')), findsOneWidget);
    expect(find.text('Demo Ward A'), findsOneWidget);
    expect(find.byKey(const Key('risk.ward.1.flood.high')), findsOneWidget);
    expect(find.byKey(const Key('risk.ward.1.landslide.low')), findsOneWidget);
    expect(find.text('Flood'), findsOneWidget);
    expect(find.text('Landslide'), findsOneWidget);
    expect(find.text('High'), findsNWidgets(2)); // ward bar + flood row
    expect(find.byIcon(Icons.warning), findsNWidgets(2));
    expect(find.text('Weather data last downloaded: 20 Dec 2026, 11:35 NPT'), findsOneWidget);
    expect(find.byKey(const Key('risk.unknownMeaning')), findsNothing);
    expect(find.textContaining('Not an official warning'), findsOneWidget);
    expect(find.text('Saved on 20 Dec 2026, 11:45 NPT'), findsOneWidget);
  });

  testWidgets('LOW flood + UNKNOWN landslide: the ward is UNKNOWN (grey ?), never LOW', (tester) async {
    await pumpCard(tester, answering([
      riskRow(level: 'LOW', assessedAt: recent),
      riskRow(hazard: 'LANDSLIDE', level: 'UNKNOWN'),
    ]));

    expect(find.byKey(const Key('risk.ward.1.overall.unknown')), findsOneWidget);
    expect(find.byKey(const Key('risk.ward.1.overall.low')), findsNothing);
    expect(find.byKey(const Key('risk.ward.1.landslide.unknown')), findsOneWidget);
    expect(find.byIcon(Icons.help_outline), findsNWidgets(2));
    expect(find.byIcon(Icons.check_circle_outline), findsNothing); // nothing that says "all clear"
    expect(find.textContaining('It does not mean it is safe'), findsOneWidget);
  });

  testWidgets('a level older than one hour is UNKNOWN, with "Last known"', (tester) async {
    final old = now.subtract(const Duration(hours: 3));
    await pumpCard(tester, answering([
      riskRow(level: 'LOW', assessedAt: old),
      riskRow(hazard: 'LANDSLIDE', level: 'LOW', assessedAt: old),
    ]));

    expect(find.byKey(const Key('risk.ward.1.overall.unknown')), findsOneWidget);
    expect(find.byKey(const Key('risk.ward.1.flood.unknown')), findsOneWidget);
    expect(find.text('Last known: Low (20 Dec 2026, 08:45 NPT)'), findsNWidgets(2));
    expect(find.byKey(const Key('risk.unknownMeaning')), findsOneWidget);
  });

  testWidgets('SIMULATED data is labelled DEMO – NOT REAL', (tester) async {
    await pumpCard(tester, answering([
      riskRow(level: 'CRITICAL', assessedAt: recent, dataSource: 'SIMULATED'),
      riskRow(hazard: 'LANDSLIDE', level: 'MODERATE', assessedAt: recent),
    ]));

    expect(find.byKey(const Key('risk.ward.1.overall.critical')), findsOneWidget);
    expect(find.byKey(const Key('risk.demo')), findsOneWidget); // only on the flood row
    expect(find.text('DEMO – NOT REAL'), findsOneWidget);
  });

  testWidgets('two wards: one section each, in the order chosen', (tester) async {
    await pumpCard(
      tester,
      answering([
        riskRow(level: 'MODERATE', assessedAt: recent),
        riskRow(hazard: 'LANDSLIDE', level: 'LOW', assessedAt: recent),
        riskRow(ward: 2, level: 'LOW', assessedAt: recent),
        riskRow(ward: 2, hazard: 'LANDSLIDE', level: 'LOW', assessedAt: recent),
      ]),
      wardIds: const [2, 1],
    );

    expect(find.byKey(const Key('risk.ward.2.overall.low')), findsOneWidget);
    expect(find.byKey(const Key('risk.ward.1.overall.moderate')), findsOneWidget);
    final y2 = tester.getTopLeft(find.text('Demo Ward B')).dy;
    final y1 = tester.getTopLeft(find.text('Demo Ward A')).dy;
    expect(y2, lessThan(y1));
  });

  testWidgets('offline with a saved copy: the levels and "No connection ... saved on"', (tester) async {
    final store = MemoryRiskStore();
    await store.save(riskJson([riskRow(level: 'MODERATE', assessedAt: recent)], lastUpdated: recent), recent);

    await pumpCard(tester, offline, store: store);

    expect(find.byKey(const Key('risk.ward.1.flood.moderate')), findsOneWidget);
    expect(
      find.text('No connection. Showing the copy saved on 20 Dec 2026, 11:35 NPT.'),
      findsOneWidget,
    );
    expect(find.byKey(const Key('risk.retry')), findsOneWidget); // in the amber line
  });

  testWidgets('offline with nothing saved: grey "not known", not safe, with retry', (tester) async {
    await pumpCard(tester, offline);

    expect(find.byKey(const Key('risk.noData')), findsOneWidget);
    expect(find.textContaining('This does not mean it is safe'), findsOneWidget);
    expect(find.byKey(const Key('risk.retry')), findsOneWidget);
  });

  testWidgets('Nepali', (tester) async {
    await pumpCard(
      tester,
      answering([
        riskRow(level: 'HIGH', assessedAt: recent),
        riskRow(hazard: 'LANDSLIDE', level: 'UNKNOWN'),
      ]),
      language: AppLanguage.ne,
    );

    expect(find.text('वर्षाका आधारमा अहिलेको जोखिम'), findsOneWidget);
    expect(find.text('डेमो वडा A'), findsOneWidget);
    expect(find.text('बाढी'), findsOneWidget);
    expect(find.text('पहिरो'), findsOneWidget);
    expect(find.text('उच्च'), findsNWidgets(2));
    expect(find.text('अज्ञात'), findsOneWidget);
  });

  testWidgets('on the Alerts screen: at the top, and reloaded with the list', (tester) async {
    var riskRequests = 0;
    var level = 'LOW';
    Future<http.Response> server(http.Request r) async {
      if (r.url.path == '/api/risk/current/') {
        riskRequests++;
        return jsonResponse(riskJson([
          riskRow(level: level, assessedAt: DateTime.now()),
          riskRow(hazard: 'LANDSLIDE', level: 'LOW', assessedAt: DateTime.now()),
        ]));
      }
      if (r.url.path == '/api/wards/') return jsonResponse(wardsGeoJson);
      return jsonResponse(<Object>[]);
    }

    final signal = RefreshSignal();
    final risk = riskWith(apiWith(server), MemoryRiskStore());
    await tester.pumpWidget(MaterialApp(
      home: ActiveAlertsScreen(
        repository: repoWith(server),
        language: AppLanguage.en,
        wardIds: const [1],
        refreshSignal: signal,
        risk: risk,
        onLanguageChanged: (_) {},
      ),
    ));
    await tester.pumpAndSettle();

    expect(riskRequests, 1);
    expect(find.byKey(const Key('risk.ward.1.overall.low')), findsOneWidget);
    expect(
      tester.getTopLeft(find.byKey(const Key('risk.card'))).dy,
      lessThan(tester.getTopLeft(find.text('My wards')).dy),
    );

    level = 'HIGH'; // a push arrived: list and card reload together
    signal.request();
    await tester.pumpAndSettle();
    expect(riskRequests, 2);
    expect(find.byKey(const Key('risk.ward.1.overall.high')), findsOneWidget);

    await tester.fling(find.byType(ListView), const Offset(0, 400), 1000); // pull to refresh
    await tester.pumpAndSettle();
    expect(riskRequests, 3);
  });
}
