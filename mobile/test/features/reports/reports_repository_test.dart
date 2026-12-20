import 'dart:convert';
import 'dart:typed_data';

import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/features/reports/report_draft.dart';
import 'package:cb_dews_nepal/features/reports/report_models.dart';
import 'package:cb_dews_nepal/features/reports/reports_repository.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../fakes.dart';

const savedReport = {
  'id': 41,
  'hazard_type': 'LANDSLIDE',
  'description': 'Mud on the road',
  'latitude': 28.205,
  'longitude': 83.975,
  'location_accuracy_m': 9.0,
  'location_adjusted': false,
  'ward': 1,
  'ward_name_en': 'Demo Ward A',
  'ward_name_ne': 'डेमो वडा A',
  'in_pilot_area': true,
  'observed_at': '2026-12-19T08:00:00Z',
  'status': 'REJECTED',
  'reporter_message': 'We could not confirm this. Please send a photo next time.',
  'reviewed_at': '2026-12-19T09:00:00Z',
  'is_simulated': true,
  'client_ref': '3f6c2a8e-0b7d-4f4e-9a51-2d8c7e1b9a10',
  'photos': [
    {'id': 3, 'url': '/api/reports/41/photos/3/', 'thumbnail_url': '/api/reports/41/photos/3/?size=thumb', 'width': 1600, 'height': 1200},
  ],
  'created_at': '2026-12-19T08:01:00Z',
};

final testDraft = ReportDraft(
  clientRef: '3f6c2a8e-0b7d-4f4e-9a51-2d8c7e1b9a10',
  hazard: ReportHazard.landslide,
  description: 'Mud on the road',
  latitude: 28.205,
  longitude: 83.975,
  accuracyM: 9,
  observedAt: DateTime.utc(2026, 12, 19, 8),
  isSimulated: true,
);

void main() {
  test('submit sends multipart form fields and each photo, as the logged-in user', () async {
    final server = FakeServer((_) async => json(savedReport, 201));
    final (session, _) = await loggedInSession(server);
    final repository = ReportsRepository(server.client(), session);

    final report = await repository.submit(testDraft, [Uint8List.fromList([0xFF, 0xD8, 1]), Uint8List.fromList([0xFF, 0xD8, 2])], ownerId: 7);

    final request = server.requests.single;
    expect(request.url.path, '/api/reports/');
    expect(request.headers['Authorization'], startsWith('Bearer '));
    expect(request.headers['content-type'], startsWith('multipart/form-data; boundary='));
    final body = latin1.decode(request.bodyBytes);
    for (final entry in testDraft.toFields().entries) {
      expect(body, contains('name="${entry.key}"\r\n\r\n${entry.value}\r\n'));
    }
    expect('name="photos"; filename='.allMatches(body), hasLength(2));
    expect(report.id, 41);
  });

  test('submit refuses, without uploading anything, if another account is logged in', () async {
    final server = FakeServer((_) async => json(savedReport, 201));
    final (session, _) = await loggedInSession(server); // account 7
    server.requests.clear();
    final error = await ReportsRepository(server.client(), session)
        .submit(testDraft, [Uint8List.fromList([0xFF, 0xD8, 1])], ownerId: 8) // made by account 8
        .then<Object?>((_) => null, onError: (Object e) => e);
    expect(error, isA<UnauthorizedException>());
    expect(server.requests, isEmpty);
  });

  test("My reports reads status, the authority's message and DEMO", () async {
    final server = FakeServer((_) async => json([savedReport]));
    final (session, _) = await loggedInSession(server);
    final [report] = await ReportsRepository(server.client(), session).mine();
    expect(server.requests.single.url.path, '/api/reports/mine/');
    expect(report.status, ReportStatus.rejected);
    expect(report.reporterMessage, 'We could not confirm this. Please send a photo next time.');
    expect(report.isSimulated, isTrue);
    expect(report.photos.single.thumbnailUrl, '/api/reports/41/photos/3/?size=thumb');
    expect(report.wardNameNe, 'डेमो वडा A');
  });

  test('validation errors keep the server reasons, per field', () async {
    final server = FakeServer((_) async => json({
          'description': ['Ensure this field has no more than 2000 characters.'],
          'detail': 'At most 3 photos per report.',
        }, 400));
    final (session, _) = await loggedInSession(server);
    final error = await ReportsRepository(server.client(), session)
        .submit(testDraft, [], ownerId: 7)
        .then<Object?>((_) => null, onError: (Object e) => e);
    expect(error, isA<ValidationException>());
    final v = error! as ValidationException;
    expect(v.general, ['At most 3 photos per report.']);
    expect(v.fieldErrors['description'], ['Ensure this field has no more than 2000 characters.']);
  });

  test('rate limit says how long to wait', () async {
    final server = FakeServer((_) async => json({'detail': 'Request was throttled.'}, 429, {'retry-after': '1200'}));
    final (session, _) = await loggedInSession(server);
    final error = await ReportsRepository(server.client(), session)
        .submit(testDraft, [], ownerId: 7)
        .then<Object?>((_) => null, onError: (Object e) => e);
    expect((error! as RateLimitedException).retryAfter, const Duration(minutes: 20));
  });

  test('ward preview: a pilot ward, or null outside every ward (404), without a login', () async {
    final server = FakeServer((request) async => request.url.queryParameters['lat'] == '28.205000'
        ? json({
            'id': 1,
            'type': 'Feature',
            'geometry': null,
            'properties': {'name_en': 'Demo Ward A', 'name_ne': 'डेमो वडा A', 'is_pilot': true, 'data_source': 'SIMULATED'},
          })
        : json({'detail': 'No ward contains this point.'}, 404));
    final (session, _) = await loggedInSession(server);
    final repository = ReportsRepository(server.client(), session);

    final ward = await repository.wardAt(28.205, 83.975);
    expect(ward!.isPilot, isTrue);
    expect(ward.isSimulated, isTrue);
    expect(server.requests.single.headers.containsKey('Authorization'), isFalse);
    expect(await repository.wardAt(27.7, 85.3), isNull);
  });
}
