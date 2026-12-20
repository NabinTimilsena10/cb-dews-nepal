import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:cb_dews_nepal/features/reports/photo_processor.dart';
import 'package:flutter_test/flutter_test.dart';

/// Stands in for the phone's JPEG encoder: records what it was asked and returns fixed bytes.
class FakeCodec implements ImageCodec {
  FakeCodec(this.size, {this.output});
  final (int, int)? size; // null = not an image
  final Uint8List? output;
  final calls = <(int, int)>[]; // (shortSide, quality)

  @override
  Future<(int, int)> sizeOf(Uint8List encoded) async => size ?? (throw Exception('not an image'));

  @override
  Future<Uint8List> toJpeg(Uint8List encoded, {required int shortSide, required int quality}) async {
    calls.add((shortSide, quality));
    return output ?? Uint8List.fromList(List.filled(400 * 1024, 1));
  }
}

void main() {
  group('target size: the long side becomes at most 1600 px, shape kept', () {
    test('landscape 4000x3000 -> 1600x1200', () => expect(targetShortSide(4000, 3000, 1600), 1200));
    test('portrait 3000x4000 -> 1200x1600 (same answer either way round)',
        () => expect(targetShortSide(3000, 4000, 1600), 1200));
    test('panorama 8000x1000 -> 1600x200', () => expect(targetShortSide(8000, 1000, 1600), 200));
    test('already small: not enlarged', () => expect(targetShortSide(1200, 900, 1600), 900));
    test('square 1600x1600 stays', () => expect(targetShortSide(1600, 1600, 1600), 1600));
  });

  test('a big camera photo is re-encoded at quality 80 with the right short side', () async {
    final codec = FakeCodec((4032, 3024));
    final original = Uint8List(3 * 1024 * 1024);
    final photo = await PhotoProcessor(codec).process(original);

    expect(codec.calls, [(1200, 80)]);
    expect(photo.originalBytes, 3 * 1024 * 1024);
    expect(photo.bytes.length, 400 * 1024);
    expect('${formatBytes(photo.originalBytes)} -> ${formatBytes(photo.bytes.length)}', '3.0 MB -> 400 KB');
  });

  test('a small photo is still re-encoded, so its EXIF is always removed', () async {
    final codec = FakeCodec((800, 600));
    await PhotoProcessor(codec).process(Uint8List(10));
    expect(codec.calls, [(600, 80)]);
  });

  test('something that is not an image is refused with a clear error', () async {
    await expectLater(
      PhotoProcessor(FakeCodec(null)).process(Uint8List.fromList([1, 2, 3])),
      throwsA(isA<PhotoProcessingException>()),
    );
  });

  test('an empty result is refused', () async {
    await expectLater(
      PhotoProcessor(FakeCodec((100, 100), output: Uint8List(0))).process(Uint8List(10)),
      throwsA(isA<PhotoProcessingException>()),
    );
  });

  test('sizes are shown in KB or MB', () {
    expect(formatBytes(900), '900 B');
    expect(formatBytes(420 * 1024), '420 KB');
    expect(formatBytes(1363149), '1.3 MB');
  });

  testWidgets('the real codec reads the size of an image without decoding it all', (tester) async {
    final png = await tester.runAsync(() async {
      final recorder = ui.PictureRecorder();
      ui.Canvas(recorder).drawRect(const ui.Rect.fromLTWH(0, 0, 300, 200), ui.Paint());
      final image = await recorder.endRecording().toImage(300, 200);
      return (await image.toByteData(format: ui.ImageByteFormat.png))!.buffer.asUint8List();
    });
    final size = await tester.runAsync(() => NativeImageCodec().sizeOf(png!));
    expect(size, (300, 200));
  });
}
