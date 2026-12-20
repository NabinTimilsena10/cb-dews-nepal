import 'dart:io';
import 'dart:typed_data';

import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/reports/device_inputs.dart';
import 'package:cb_dews_nepal/features/reports/outbox.dart';
import 'package:cb_dews_nepal/features/reports/outbox_sender.dart';
import 'package:cb_dews_nepal/features/reports/photo_processor.dart';
import 'package:cb_dews_nepal/features/reports/report_draft.dart';
import 'package:cb_dews_nepal/features/reports/report_models.dart';
import 'package:cb_dews_nepal/features/reports/report_wizard_screen.dart';
import 'package:cb_dews_nepal/features/reports/reporting_services.dart';
import 'package:cb_dews_nepal/features/reports/reports_repository.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../fakes.dart';
import 'photo_processor_test.dart' show FakeCodec;

class FakeLocation implements LocationProvider {
  FakeLocation(this.result);
  Object result; // a GpsFix or a LocationFailure
  @override
  Future<GpsFix> currentFix() async => result is GpsFix ? result as GpsFix : throw result;
  @override
  Future<GpsFix?> fixIfAllowed() async => result is GpsFix ? result as GpsFix : null;
  @override
  Future<void> openSettings(LocationProblem problem) async {}
}

class FakePhotos implements PhotoSource {
  @override
  Future<Uint8List?> takePhoto() async => Uint8List.fromList([1, 2, 3]);
  @override
  Future<List<Uint8List>> pickFromGallery(int max) async => List.filled(max, Uint8List.fromList([4, 5]));
}

void main() {
  late Directory temp;
  late List<ReportDraft> sent;
  late Map<String, Object?> wardAnswer;

  setUp(() async {
    temp = await Directory.systemTemp.createTemp('wizard_test');
    sent = [];
    wardAnswer = {'detail': 'No ward contains this point.'};
  });
  tearDown(() => temp.delete(recursive: true));

  Future<ReportingServices> services(WidgetTester tester, LocationProvider location) async {
    final server = FakeServer((request) async => json(wardAnswer, wardAnswer.containsKey('detail') ? 404 : 200));
    final (session, _) = (await tester.runAsync(() => loggedInSession(server)))!;
    return ReportingServices(
      auth: session,
      repository: ReportsRepository(server.client(), session),
      sender: OutboxSender(
        outbox: Outbox(temp),
        currentUserId: () => session.user?.id,
        submitReport: (draft, photos, {required ownerId}) async {
          sent.add(draft);
          return MyReport(
            id: 1, hazard: draft.hazard, description: draft.description, latitude: draft.latitude,
            longitude: draft.longitude, status: ReportStatus.submitted, observedAt: draft.observedAt, createdAt: DateTime.now(),
          );
        },
      ),
      location: location,
      photos: FakePhotos(),
      processor: PhotoProcessor(FakeCodec((4000, 3000), output: Uint8List(300 * 1024))),
      showMap: false,
    );
  }

  Future<void> open(WidgetTester tester, ReportingServices s, {AppLanguage language = AppLanguage.en}) async {
    await tester.pumpWidget(MaterialApp(
      home: Builder(
        builder: (context) => Scaffold(
          body: TextButton(
            onPressed: () => Navigator.of(context).push(MaterialPageRoute<WizardOutcome>(
              builder: (_) => ReportWizardScreen(services: s, language: language),
            )),
            child: const Text('open'),
          ),
        ),
      ),
    ));
    await tester.tap(find.text('open'));
    await tester.pumpAndSettle();
  }

  Future<void> next(WidgetTester tester) async {
    await tester.tap(find.byKey(const Key('report.next')));
    await tester.pumpAndSettle();
  }

  testWidgets('cannot go on without choosing a hazard or with a too short description', (tester) async {
    await open(tester, await services(tester, FakeLocation(const GpsFix(latitude: 28.205, longitude: 83.975, accuracyM: 8))));

    await next(tester);
    expect(find.text('Choose one.'), findsOneWidget); // still on step 1
    expect(find.textContaining('1/5'), findsOneWidget);

    await tester.tap(find.byKey(const Key('report.hazard.LANDSLIDE')));
    await tester.pump();
    await next(tester);
    expect(find.textContaining('2/5'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('report.description')), 'mud');
    await next(tester);
    expect(find.text('Please write at least 10 characters.'), findsOneWidget);
    expect(find.textContaining('2/5'), findsOneWidget);

    await tester.enterText(find.byKey(const Key('report.description')), 'Mud and rocks on the road');
    await tester.pump();
    expect(find.text('Please write at least 10 characters.'), findsNothing);
    await next(tester);
    expect(find.textContaining('3/5'), findsOneWidget);

    await next(tester); // no location yet
    expect(find.text('Please get the location first.'), findsOneWidget);
  });

  testWidgets('full report: GPS accuracy, outside-pilot warning, photos with sizes, then sent', (tester) async {
    final s = await services(tester, FakeLocation(const GpsFix(latitude: 27.7, longitude: 85.3, accuracyM: 14.6)));
    await open(tester, s);

    await tester.tap(find.byKey(const Key('report.hazard.FLOOD')));
    await next(tester);
    await tester.enterText(find.byKey(const Key('report.description')), 'River is over the bridge');
    await next(tester);

    expect(find.textContaining('only for this report'), findsOneWidget); // the one-sentence reason
    await tester.runAsync(() async {
      await tester.tap(find.byKey(const Key('report.useLocation')));
      await Future<void>.delayed(const Duration(milliseconds: 50));
    });
    await tester.pumpAndSettle();
    expect(find.text('GPS accuracy: about 15 m'), findsOneWidget);
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50))); // ward preview request
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('report.outsidePilot')), findsOneWidget); // warns...
    await next(tester); // ...but allows
    expect(find.textContaining('4/5'), findsOneWidget);

    expect(find.byKey(const Key('report.privacy')), findsOneWidget);
    await tester.runAsync(() async {
      await tester.tap(find.byKey(const Key('report.gallery')));
      await Future<void>.delayed(const Duration(milliseconds: 50));
    });
    await tester.pumpAndSettle();
    expect(find.text('3/3 photos · At most 3 photos.'), findsOneWidget);
    expect(find.text('2 B → 300 KB'), findsNWidgets(3));
    expect(find.text('Total to send: 900 KB'), findsOneWidget);

    await next(tester);
    expect(find.textContaining('5/5'), findsOneWidget);
    await tester.tap(find.byKey(const Key('report.send')));
    // Saving to the outbox is real file I/O: give it real time (up to 10 s) until the wizard closes.
    // (pumpAndSettle alone never settles while the sending spinner turns.)
    for (var i = 0; i < 100 && find.byType(ReportWizardScreen).evaluate().isNotEmpty; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 100)));
      await tester.pump(const Duration(milliseconds: 100));
    }
    await tester.pumpAndSettle();

    final draft = sent.single;
    expect(draft.hazard, ReportHazard.flood);
    expect(draft.description, 'River is over the bridge');
    expect((draft.latitude, draft.longitude, draft.accuracyM, draft.locationAdjusted), (27.7, 85.3, 14.6, false));
    expect(draft.isSimulated, isFalse);
    expect(find.byType(ReportWizardScreen), findsNothing); // closed after sending
  });

  testWidgets('location permission refused: the reason and a retry are shown, no crash', (tester) async {
    final location = FakeLocation(const LocationFailure(LocationProblem.deniedForever));
    await open(tester, await services(tester, location));
    await tester.tap(find.byKey(const Key('report.hazard.OTHER')));
    await next(tester);
    await tester.enterText(find.byKey(const Key('report.description')), 'Tree fell on the road');
    await next(tester);
    await tester.runAsync(() async {
      await tester.tap(find.byKey(const Key('report.useLocation')));
      await Future<void>.delayed(const Duration(milliseconds: 20));
    });
    await tester.pumpAndSettle();
    expect(find.textContaining('Location permission is off'), findsOneWidget);
    expect(find.text('Open settings'), findsOneWidget);
  });

  testWidgets('Nepali text throughout', (tester) async {
    await open(tester, await services(tester, FakeLocation(const GpsFix(latitude: 1, longitude: 1))), language: AppLanguage.ne);
    expect(find.text('जोखिमको सूचना दिनुहोस्'), findsOneWidget);
    expect(find.text('बाढी'), findsOneWidget);
    expect(find.textContaining('१/५'), findsOneWidget);
  });
}
