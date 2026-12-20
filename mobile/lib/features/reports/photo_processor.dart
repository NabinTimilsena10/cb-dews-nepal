import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter_image_compress/flutter_image_compress.dart';

/// The longest side of a photo after compression, and its JPEG quality. About 200-600 KB
/// per photo: enough detail for staff, cheap enough on mobile data.
const photoMaxSide = 1600;
const photoQuality = 80;

/// A photo ready to send: always JPEG, at most [photoMaxSide] px, without EXIF
/// (so no GPS position or camera details inside the file).
class ProcessedPhoto {
  const ProcessedPhoto({required this.bytes, required this.originalBytes});
  final Uint8List bytes;

  /// The size before compression, to show the saving ("3.1 MB -> 420 KB").
  final int originalBytes;
}

class PhotoProcessingException implements Exception {
  const PhotoProcessingException(this.detail);
  final String detail;
  @override
  String toString() => 'PhotoProcessingException: $detail';
}

/// The image operations the processor needs. The real one runs on the phone
/// ([NativeImageCodec]); tests use a fake.
abstract class ImageCodec {
  /// Width and height of an encoded image (JPEG, PNG, WebP, HEIC...), without decoding all of it.
  Future<(int, int)> sizeOf(Uint8List encoded);

  /// Re-encode as JPEG so that its SHORTER side is about [shortSide] px, dropping EXIF.
  Future<Uint8List> toJpeg(Uint8List encoded, {required int shortSide, required int quality});
}

class PhotoProcessor {
  PhotoProcessor(this._codec, {this.maxSide = photoMaxSide, this.quality = photoQuality});

  final ImageCodec _codec;
  final int maxSide;
  final int quality;

  /// Shrink and clean one photo. Small photos are not enlarged, but are still re-encoded,
  /// so EXIF is always removed. Throws PhotoProcessingException if it is not a readable image.
  Future<ProcessedPhoto> process(Uint8List original) async {
    final (int, int) size;
    try {
      size = await _codec.sizeOf(original);
    } on Object catch (e) {
      throw PhotoProcessingException('not a readable image: $e');
    }
    final shortSide = targetShortSide(size.$1, size.$2, maxSide);
    final Uint8List jpeg;
    try {
      jpeg = await _codec.toJpeg(original, shortSide: shortSide, quality: quality);
    } on Object catch (e) {
      throw PhotoProcessingException('could not compress: $e');
    }
    if (jpeg.isEmpty) throw const PhotoProcessingException('empty result');
    return ProcessedPhoto(bytes: jpeg, originalBytes: original.length);
  }
}

/// The short side that makes the LONG side at most [maxSide], keeping the shape.
/// (The compressor is told the short side because it scales by its smaller ratio;
/// this way the answer is the same whichever way round the camera stored the photo.)
int targetShortSide(int width, int height, int maxSide) {
  final long = width > height ? width : height;
  final short = width > height ? height : width;
  if (long <= maxSide) return short; // already small: keep the size
  return (short * maxSide / long).floor().clamp(1, maxSide);
}

/// "420 KB" / "1.3 MB".
String formatBytes(int bytes) {
  if (bytes < 1024) return '$bytes B';
  if (bytes < 1024 * 1024) return '${(bytes / 1024).round()} KB';
  return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
}

/// The real codec: sizes from Flutter's image decoder, compression by the phone's own
/// JPEG encoder (flutter_image_compress), with EXIF removed (keepExif: false) and the
/// photo turned upright from its EXIF orientation first.
class NativeImageCodec implements ImageCodec {
  @override
  Future<(int, int)> sizeOf(Uint8List encoded) async {
    final buffer = await ui.ImmutableBuffer.fromUint8List(encoded);
    final descriptor = await ui.ImageDescriptor.encoded(buffer);
    final size = (descriptor.width, descriptor.height);
    descriptor.dispose();
    buffer.dispose();
    return size;
  }

  @override
  Future<Uint8List> toJpeg(Uint8List encoded, {required int shortSide, required int quality}) =>
      FlutterImageCompress.compressWithList(
        encoded,
        minWidth: shortSide,
        minHeight: shortSide,
        quality: quality,
        format: CompressFormat.jpeg,
        keepExif: false,
        autoCorrectionAngle: true,
      );
}
