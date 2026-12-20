import 'dart:math';

import 'package:cb_dews_nepal/features/reports/report_draft.dart';
import 'package:cb_dews_nepal/features/reports/report_models.dart';
import 'package:flutter_test/flutter_test.dart';

ReportDraft draft({bool adjusted = false, double? accuracy = 12.34, bool simulated = false}) => ReportDraft(
      clientRef: '3f6c2a8e-0b7d-4f4e-9a51-2d8c7e1b9a10',
      hazard: ReportHazard.heavyRain,
      description: '  Water over the road near the school.  ',
      latitude: 28.2050123456,
      longitude: 83.9751234567,
      accuracyM: accuracy,
      locationAdjusted: adjusted,
      observedAt: DateTime.utc(2026, 12, 19, 8, 30),
      isSimulated: simulated,
    );

void main() {
  group('description', () {
    test('must say something useful but stay short', () {
      expect(checkDescription(''), DescriptionProblem.tooShort);
      expect(checkDescription('   flood   '), DescriptionProblem.tooShort); // 5 letters after trimming
      expect(checkDescription('River over bridge'), isNull);
      expect(checkDescription('x' * maxDescriptionLength), isNull);
      expect(checkDescription('x' * (maxDescriptionLength + 1)), DescriptionProblem.tooLong);
    });

    test('Nepali text counts too', () {
      expect(checkDescription('खोलाको पानी पुलमाथि आयो'), isNull);
    });
  });

  group('payload for POST /api/reports/', () {
    test('has every field the server expects, as text', () {
      expect(draft().toFields(), {
        'hazard_type': 'HEAVY_RAIN',
        'description': 'Water over the road near the school.',
        'latitude': '28.205012',
        'longitude': '83.975123',
        'location_accuracy_m': '12.3',
        'location_adjusted': 'false',
        'observed_at': '2026-12-19T08:30:00.000Z',
        'is_simulated': 'false',
        'client_ref': '3f6c2a8e-0b7d-4f4e-9a51-2d8c7e1b9a10',
      });
    });

    test('a moved pin is marked and sends no GPS accuracy (it does not describe that point)', () {
      final fields = draft(adjusted: true).toFields();
      expect(fields['location_adjusted'], 'true');
      expect(fields.containsKey('location_accuracy_m'), isFalse);
    });

    test('unknown accuracy is left out; demo reports say so', () {
      expect(draft(accuracy: null).toFields().containsKey('location_accuracy_m'), isFalse);
      expect(draft(simulated: true).toFields()['is_simulated'], 'true');
    });

    test('local times are sent in UTC', () {
      final local = ReportDraft(
        clientRef: 'x', hazard: ReportHazard.flood, description: 'River over bridge', latitude: 0, longitude: 0,
        observedAt: DateTime.utc(2026, 12, 19, 8, 30).toLocal(),
      );
      expect(local.toFields()['observed_at'], '2026-12-19T08:30:00.000Z');
    });
  });

  test('a draft survives being saved as JSON (the outbox)', () {
    final original = draft(adjusted: true, simulated: true);
    final copy = ReportDraft.fromJson(original.toJson());
    expect(copy.toFields(), original.toFields());
  });

  test('client refs are random version-4 UUIDs', () {
    final ref = newClientRef(Random(1));
    expect(ref, matches(RegExp(r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')));
    expect(newClientRef(), isNot(newClientRef()));
  });

  test('hazard and status values match the server', () {
    expect(ReportHazard.values.map((h) => h.apiValue), ['FLOOD', 'LANDSLIDE', 'HEAVY_RAIN', 'ROAD_BLOCKED', 'OTHER']);
    expect(ReportStatus.fromApi('UNDER_REVIEW'), ReportStatus.underReview);
    expect(ReportStatus.fromApi('SOMETHING_NEW'), ReportStatus.unknown);
  });
}
