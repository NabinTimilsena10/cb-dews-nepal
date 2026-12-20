import 'dart:convert';
import 'dart:io';

import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/features/alerts/models/alert.dart' show Hazard, Severity;
import 'package:cb_dews_nepal/features/offline/offline_content.dart' show ContentOrigin;
import 'package:cb_dews_nepal/features/risk/risk_models.dart';
import 'package:cb_dews_nepal/features/risk/risk_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

import '../../fake_api.dart' show jsonResponse;
import 'risk_fixture.dart';

/// Reading the risk answer, the "too old = UNKNOWN" rule, the ward's overall level,
/// and the copy saved on the phone.
void main() {
  final now = DateTime.utc(2026, 12, 20, 6, 0);
  CurrentRiskData parse(Object json) => CurrentRiskData.fromJson(jsonDecode(jsonEncode(json)));

  group('CurrentRiskData', () {
    test('reads levels, hazards, times, the SIMULATED flag and the last download', () {
      final data = parse(riskJson([
        riskRow(level: 'HIGH', assessedAt: now, dataSource: 'SIMULATED'),
        riskRow(hazard: 'LANDSLIDE', level: 'UNKNOWN'),
      ], lastUpdated: now));

      final flood = data.rows.first;
      expect(flood.hazard, Hazard.flood);
      expect(flood.level, Severity.high);
      expect(flood.assessedAt, now);
      expect(flood.simulated, isTrue);
      expect(data.rows.last.level, Severity.unknown);
      expect(data.rows.last.assessedAt, isNull);
      expect(data.lastUpdated, now);
      expect(data.wardName(1), (en: 'Demo Ward A', ne: 'डेमो वडा A'));
    });

    test('a level this app does not know is UNKNOWN, never LOW', () {
      final data = parse(riskJson([riskRow(level: 'EXTREME', assessedAt: now)]));
      expect(data.rows.single.level, Severity.unknown);
    });

    test('a ward the server did not send gets UNKNOWN flood and landslide', () {
      final rows = parse(riskJson([riskRow(level: 'LOW', assessedAt: now)])).forWard(99);
      expect([for (final r in rows) (r.hazard, r.level)], [
        (Hazard.flood, Severity.unknown),
        (Hazard.landslide, Severity.unknown),
      ]);
    });

    test('a broken answer is a DataFormatException', () {
      expect(() => CurrentRiskData.fromJson([]), throwsA(isA<DataFormatException>()));
      expect(() => CurrentRiskData.fromJson({'results': [{'ward': 1}]}), throwsA(isA<DataFormatException>()));
      expect(
        () => parse(riskJson([riskRow()..['assessed_at'] = 'yesterday'])),
        throwsA(isA<DataFormatException>()),
      );
    });
  });

  group('too old = UNKNOWN', () {
    HazardRisk row(String level, Duration age) =>
        parse(riskJson([riskRow(level: level, assessedAt: now.subtract(age))])).rows.single;

    test('a recent level is shown as it is', () {
      expect(row('LOW', const Duration(minutes: 20)).levelAt(now), Severity.low);
      expect(row('HIGH', const Duration(minutes: 59)).levelAt(now), Severity.high);
    });

    test('older than one hour: UNKNOWN (an old LOW must not look safe), but the last level is kept', () {
      final old = row('LOW', const Duration(hours: 1, minutes: 1));
      expect(old.isStale(now), isTrue);
      expect(old.levelAt(now), Severity.unknown);
      expect(old.level, Severity.low); // for "Last known: Low"
      expect(row('CRITICAL', const Duration(hours: 3)).levelAt(now), Severity.unknown);
    });

    test('UNKNOWN is never "stale"', () {
      expect(row('UNKNOWN', const Duration(days: 2)).isStale(now), isFalse);
    });
  });

  group('overallLevel', () {
    test('the most serious hazard', () {
      expect(overallLevel([Severity.moderate, Severity.critical]), Severity.critical);
      expect(overallLevel([Severity.high, Severity.unknown]), Severity.high);
      expect(overallLevel([Severity.low, Severity.low]), Severity.low);
    });

    test('LOW only when every hazard is known: LOW + UNKNOWN is UNKNOWN', () {
      expect(overallLevel([Severity.low, Severity.unknown]), Severity.unknown);
      expect(overallLevel([Severity.unknown, Severity.unknown]), Severity.unknown);
    });
  });

  group('RiskStore and CurrentRisk', () {
    late Directory temp;
    setUp(() async => temp = await Directory.systemTemp.createTemp('risk_test'));
    tearDown(() => temp.delete(recursive: true));
    Future<http.Response> offline(http.Request _) async => throw const SocketException('no network');
    final answer = riskJson([riskRow(level: 'MODERATE', assessedAt: now)], lastUpdated: now);

    test('RiskStore: saves and loads with the time; nothing or a damaged file is null', () async {
      final store = RiskStore(File('${temp.path}/risk_current.json'));
      expect(await store.load(), isNull);

      await store.save(answer, now);
      final saved = await store.load();
      expect(saved!.savedAt, now);
      expect(saved.data.rows.single.level, Severity.moderate);
      expect(File('${temp.path}/risk_current.json.tmp').existsSync(), isFalse);

      await File('${temp.path}/risk_current.json').writeAsString('{"saved_at": "2026", "ri');
      expect(await store.load(), isNull);
    });

    test('online: downloads, saves on the phone, shows it as fresh', () async {
      final store = RiskStore(File('${temp.path}/risk_current.json'));
      final risk = riskWith(apiWith((_) async => jsonResponse(answer)), store, clock: () => now);

      await risk.start();

      expect(risk.origin, ContentOrigin.fresh);
      expect(risk.savedAt, now);
      expect(risk.lastError, isNull);
      expect(risk.data!.rows.single.level, Severity.moderate);
      expect((await store.load())!.data.rows, hasLength(1));
    });

    test('offline: shows the saved copy and remembers the network error', () async {
      final store = RiskStore(File('${temp.path}/risk_current.json'));
      await store.save(answer, now);
      final risk = riskWith(apiWith(offline), store);

      await risk.start();

      expect(risk.origin, ContentOrigin.saved);
      expect(risk.savedAt, now);
      expect(risk.lastError, isA<NetworkException>());
      expect(risk.data!.rows.single.level, Severity.moderate);
    });

    test('a broken answer does not replace (or overwrite) the saved copy', () async {
      final store = RiskStore(File('${temp.path}/risk_current.json'));
      await store.save(answer, now);
      final risk = riskWith(apiWith((_) async => jsonResponse({'results': 'oops'})), store);

      await risk.start();

      expect(risk.origin, ContentOrigin.saved);
      expect(risk.lastError, isA<DataFormatException>());
      expect((await store.load())!.data.rows.single.level, Severity.moderate);
    });

    test('nothing saved and offline: no data, the error is kept', () async {
      final risk = riskWith(apiWith(offline), RiskStore(File('${temp.path}/risk_current.json')));
      await risk.start();
      expect(risk.data, isNull);
      expect(risk.origin, ContentOrigin.none);
      expect(risk.lastError, isA<NetworkException>());
    });
  });
}
