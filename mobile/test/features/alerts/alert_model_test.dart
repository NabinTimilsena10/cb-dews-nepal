import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/alerts/models/alert.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../fixtures.dart';

void main() {
  group('Alert.fromJson', () {
    test('reads every field of an API alert', () {
      final alert = Alert.fromJson(simulatedAlertJson());

      expect(alert.id, 1);
      expect(alert.severity, Severity.moderate);
      expect(alert.hazard, Hazard.flood);
      expect(alert.sourceType, SourceType.simulated);
      expect(alert.isSimulated, isTrue);
      expect(alert.sourceName, 'CB-DEWS demo data (simulated)');
      expect(alert.wardIds, [1, 2]);
      // 21:22:10 at +05:45 is 15:37:10 UTC.
      expect(alert.expiresAt.toUtc(), DateTime.utc(2026, 12, 19, 15, 37, 10, 100, 854));
      expect(alert.publishedAt, isNotNull);
    });

    test('gives text in the chosen language', () {
      final alert = Alert.fromJson(simulatedAlertJson());

      expect(alert.title(AppLanguage.en), startsWith('[DEMO - NOT REAL]'));
      expect(alert.title(AppLanguage.ne), contains('बाढी चेतावनी'));
      expect(alert.instructions(AppLanguage.ne), 'केही गर्नु पर्दैन।');
    });

    test('falls back to the other language when one is empty', () {
      final alert = Alert.fromJson(simulatedAlertJson()..['message_ne'] = '');

      expect(alert.message(AppLanguage.ne), alert.messageEn);
    });

    test('maps every severity and source value', () {
      const severities = {
        'LOW': Severity.low,
        'MODERATE': Severity.moderate,
        'HIGH': Severity.high,
        'CRITICAL': Severity.critical,
        'SOMETHING_NEW': Severity.unknown,
      };
      severities.forEach((api, expected) {
        expect(Alert.fromJson(simulatedAlertJson()..['severity'] = api).severity, expected);
      });

      const sources = {
        'OFFICIAL': SourceType.official,
        'ADMIN': SourceType.admin,
        'AUTO_THRESHOLD': SourceType.autoThreshold,
        'COMMUNITY': SourceType.community,
        'SIMULATED': SourceType.simulated,
        'SOMETHING_NEW': SourceType.unknown,
      };
      sources.forEach((api, expected) {
        expect(Alert.fromJson(simulatedAlertJson()..['source_type'] = api).sourceType, expected);
      });
    });

    test('accepts a missing published_at', () {
      final alert = Alert.fromJson(simulatedAlertJson()..['published_at'] = null);
      expect(alert.publishedAt, isNull);
    });

    test('throws DataFormatException when a required field is missing', () {
      expect(
        () => Alert.fromJson(simulatedAlertJson()..remove('expires_at')),
        throwsA(isA<DataFormatException>()),
      );
    });

    test('throws DataFormatException for a bad date', () {
      expect(
        () => Alert.fromJson(simulatedAlertJson()..['expires_at'] = 'not a date'),
        throwsA(isA<DataFormatException>()),
      );
    });
  });
}
