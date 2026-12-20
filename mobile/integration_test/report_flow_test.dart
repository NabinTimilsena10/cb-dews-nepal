// On-phone end-to-end test of accounts and hazard reporting, against the real backend
// (http://localhost:8000 through "adb reverse tcp:8000 tcp:8000").
//
// GPS and camera are replaced by fakes: a fixed point inside Demo Ward A, and a generated
// 3000x2000 "camera photo" that carries an EXIF block. Everything else is real: secure
// storage, the phone's JPEG encoder, the outbox, HTTP, Firebase push.
//
// The test citizen's number and password are given at build time (never stored in a file):
//   flutter test integration_test/report_flow_test.dart -d <device>
//     --dart-define=E2E_PHONE=9800000096 --dart-define=E2E_PASSWORD=<random>
// While it waits for the status to change, run on the computer:
//   docker compose exec backend python manage.py e2e_mobile verify --phone 9800000096
// and afterwards:
//   docker compose exec backend python manage.py e2e_mobile cleanup --phone 9800000096
import 'dart:io';
import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:cb_dews_nepal/bootstrap.dart';
import 'package:cb_dews_nepal/features/auth/token_store.dart';
import 'package:cb_dews_nepal/features/reports/device_inputs.dart';
import 'package:cb_dews_nepal/features/reports/my_reports_screen.dart';
import 'package:cb_dews_nepal/features/reports/photo_processor.dart';
import 'package:cb_dews_nepal/features/reports/report_models.dart';
import 'package:flutter_image_compress/flutter_image_compress.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:path_provider/path_provider.dart';
import 'package:shared_preferences/shared_preferences.dart';

const phone = String.fromEnvironment('E2E_PHONE');
const password = String.fromEnvironment('E2E_PASSWORD');
const testName = 'E2E Mobile Citizen (SIMULATED)';

/// Inside Demo Ward A (a SIMULATED TEST ward: lng 83.970-83.980, lat 28.200-28.210). It is hidden
/// from the public, so the app is built with includeTestWards.
class FakeGps implements LocationProvider {
  @override
  Future<GpsFix> currentFix() async => const GpsFix(latitude: 28.2051, longitude: 83.9752, accuracyM: 6);
  @override
  Future<GpsFix?> fixIfAllowed() => currentFix();
  @override
  Future<void> openSettings(LocationProblem problem) async {}
}

/// A generated "camera photo": 3000x2000 JPEG with an EXIF block, like a real phone camera's.
class GeneratedCamera implements PhotoSource {
  Uint8List? last;

  @override
  Future<Uint8List?> takePhoto() async => last = await cameraLikeJpeg();

  @override
  Future<List<Uint8List>> pickFromGallery(int max) async => [await cameraLikeJpeg()];
}

Future<Uint8List> cameraLikeJpeg() async {
  const w = 3000, h = 2000;
  final recorder = ui.PictureRecorder();
  final canvas = ui.Canvas(recorder);
  canvas.drawRect(
    const ui.Rect.fromLTWH(0, 0, w + 0.0, h + 0.0),
    ui.Paint()..shader = ui.Gradient.linear(ui.Offset.zero, const ui.Offset(w + 0.0, h + 0.0), [const ui.Color(0xFF1565C0), const ui.Color(0xFF8D6E63)]),
  );
  final image = await recorder.endRecording().toImage(w, h);
  final png = (await image.toByteData(format: ui.ImageByteFormat.png))!.buffer.asUint8List();
  final jpeg = await FlutterImageCompress.compressWithList(png, minWidth: w, minHeight: h, quality: 90);
  // Insert an APP1 "Exif" segment right after the JPEG start marker (FF D8): a minimal
  // big-endian TIFF header with one empty directory. The app must remove it.
  const tiff = [0x4D, 0x4D, 0x00, 0x2A, 0x00, 0x00, 0x00, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00];
  final payload = [...'Exif'.codeUnits, 0, 0, ...tiff];
  final length = payload.length + 2;
  return Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE1, length >> 8, length & 0xFF, ...payload, ...jpeg.sublist(2)]);
}

bool hasExif(Uint8List jpeg) {
  final text = String.fromCharCodes(jpeg.take(4096));
  return text.contains('Exif');
}

/// Pump until [finder] finds something (pumpAndSettle never ends while a spinner turns).
Future<void> pumpUntil(WidgetTester tester, Finder finder, {Duration timeout = const Duration(seconds: 30)}) async {
  final end = DateTime.now().add(timeout);
  while (DateTime.now().isBefore(end)) {
    await tester.pump(const Duration(milliseconds: 200));
    if (finder.evaluate().isNotEmpty) return;
  }
  throw TestFailure('Timed out after $timeout waiting for $finder');
}

/// Lets a page transition finish: during one, taps land on the old page (pumpUntil returns
/// as soon as the new page exists, which is while it is still sliding in).
Future<void> settleTransition(WidgetTester tester) async {
  for (var i = 0; i < 10; i++) {
    await tester.pump(const Duration(milliseconds: 100));
  }
}

Future<void> tapAndPump(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pump();
  await tester.tap(finder);
  await tester.pump(const Duration(milliseconds: 300));
}

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  // A tap that would miss its widget fails at once instead of a confusing error later.
  WidgetController.hitTestWarningShouldBeFatal = true;

  testWidgets('register, report with GPS and photo, see it verified in My reports', (tester) async {
    expect(phone, isNotEmpty, reason: 'pass --dart-define=E2E_PHONE=...');
    expect(password, isNotEmpty, reason: 'pass --dart-define=E2E_PASSWORD=...');

    // Start logged out with an empty outbox. The user's own ward and language settings are kept.
    await FlutterSecureStore().deleteAll();
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('auth.had_session');
    await prefs.setBool('push.permission_explained', true); // no permission dialog during the test
    final outbox = Directory('${(await getApplicationSupportDirectory()).path}/outbox');
    if (await outbox.exists()) await outbox.delete(recursive: true);

    // The phone's own compressor: 3000x2000 with EXIF -> at most 1600 px, JPEG, no EXIF.
    final original = await cameraLikeJpeg();
    expect(hasExif(original), isTrue);
    final processed = await PhotoProcessor(NativeImageCodec()).process(original);
    final (pw, ph) = await NativeImageCodec().sizeOf(processed.bytes);
    // Rounded down, so the long side is never over 1600 (3000x2000 -> about 1599x1066).
    expect(pw, inInclusiveRange(1590, 1600));
    expect(ph, inInclusiveRange(1055, 1067));
    expect(processed.bytes.sublist(0, 2), [0xFF, 0xD8]);
    expect(hasExif(processed.bytes), isFalse);
    debugPrint('E2E photo: ${formatBytes(processed.originalBytes)} -> ${formatBytes(processed.bytes.length)}, ${pw}x$ph');

    final camera = GeneratedCamera();
    runApp(await buildApp(location: FakeGps(), photos: camera, simulateReports: true, includeTestWards: true));
    await tester.pump(const Duration(seconds: 1));

    // First launch on this phone? Choose the first ward in setup (the report itself is placed in Demo Ward A).
    if (find.byType(CheckboxListTile).evaluate().isNotEmpty || find.byType(CircularProgressIndicator).evaluate().isNotEmpty) {
      final homeShown = find.byKey(const Key('home.reportHazard'));
      if (homeShown.evaluate().isEmpty) {
        await pumpUntil(tester, find.byType(CheckboxListTile));
        await tapAndPump(tester, find.byType(CheckboxListTile).first);
        await tapAndPump(tester, find.byType(FilledButton).last);
      }
    }

    // Reporting asks for an account first.
    await pumpUntil(tester, find.byKey(const Key('home.reportHazard')));
    await tapAndPump(tester, find.byKey(const Key('home.reportHazard')));
    await pumpUntil(tester, find.byKey(const Key('auth.phone')));
    await settleTransition(tester);
    await tapAndPump(tester, find.byIcon(Icons.person_add_alt).first); // "Register"
    await tester.enterText(find.byKey(const Key('auth.phone')), phone);
    await tester.enterText(find.byKey(const Key('auth.name')), testName);
    await tester.enterText(find.byKey(const Key('auth.password')), password);
    await tester.enterText(find.byKey(const Key('auth.confirm')), password);
    await tester.testTextInput.receiveAction(TextInputAction.done);
    await tapAndPump(tester, find.byKey(const Key('auth.submit')));

    // The report wizard.
    await pumpUntil(tester, find.byKey(const Key('report.hazard.FLOOD')));
    await settleTransition(tester);
    await tapAndPump(tester, find.byKey(const Key('report.hazard.FLOOD')));
    await tapAndPump(tester, find.byKey(const Key('report.next')));
    await pumpUntil(tester, find.byKey(const Key('report.description')));
    await tester.enterText(find.byKey(const Key('report.description')), '[TEST - SIMULATED] e2e mobile report. Not real.');
    await tapAndPump(tester, find.byKey(const Key('report.next')));

    await pumpUntil(tester, find.byKey(const Key('report.useLocation')));
    await tapAndPump(tester, find.byKey(const Key('report.useLocation')));
    await pumpUntil(tester, find.byKey(const Key('report.accuracy')));
    await pumpUntil(tester, find.byKey(const Key('report.ward'))); // Demo Ward A, from /api/wards/locate
    await tapAndPump(tester, find.byKey(const Key('report.next')));

    await pumpUntil(tester, find.byKey(const Key('report.privacy')));
    await tapAndPump(tester, find.byKey(const Key('report.camera')));
    await pumpUntil(tester, find.byKey(const Key('report.photo.0')));
    await pumpUntil(tester, find.byKey(const Key('report.totalSize')));
    await tapAndPump(tester, find.byKey(const Key('report.next')));
    await pumpUntil(tester, find.byKey(const Key('report.send')));
    await tapAndPump(tester, find.byKey(const Key('report.send')));

    // My reports opens with the new report, sent (not waiting in the outbox).
    final submitted = find.byWidgetPredicate((w) => w is ReportStatusBadge && w.status == ReportStatus.submitted);
    await pumpUntil(tester, submitted, timeout: const Duration(seconds: 90));
    await settleTransition(tester);
    expect(find.textContaining('Waiting to send'), findsNothing);
    debugPrint('E2E_REPORT_SUBMITTED'); // the computer now verifies it as staff (e2e_mobile verify)

    // Wait for the authority's decision: refresh by pulling down every few seconds (a report
    // push also refreshes the list by itself).
    final verified = find.byWidgetPredicate((w) => w is ReportStatusBadge && w.status == ReportStatus.verified);
    final end = DateTime.now().add(const Duration(minutes: 10));
    while (verified.evaluate().isEmpty && DateTime.now().isBefore(end)) {
      await tester.fling(find.byKey(const Key('myReports.list')), const Offset(0, 400), 1500);
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 4));
    }
    expect(verified, findsOneWidget, reason: 'status did not change to VERIFIED within 10 minutes');
    expect(find.text('[TEST - SIMULATED] Verified by e2e_mobile. Not real.'), findsOneWidget); // the authority's message
    debugPrint('E2E_REPORT_VERIFIED');

    // Log out again (the phone is unlinked from the test account).
    await tester.pageBack();
    await pumpUntil(tester, find.byKey(const Key('home.account')));
    await settleTransition(tester);
    await tapAndPump(tester, find.byKey(const Key('home.account')));
    await pumpUntil(tester, find.byKey(const Key('menu.logout')));
    await settleTransition(tester);
    await tapAndPump(tester, find.byKey(const Key('menu.logout')));
    await tester.pump(const Duration(seconds: 3));
    await tapAndPump(tester, find.byKey(const Key('home.account')));
    await pumpUntil(tester, find.byKey(const Key('menu.login')));
    debugPrint('E2E_LOGGED_OUT');
  });
}
