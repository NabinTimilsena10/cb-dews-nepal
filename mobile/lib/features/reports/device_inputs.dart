import 'dart:typed_data';

import 'package:geolocator/geolocator.dart';
import 'package:image_picker/image_picker.dart';

/// A GPS reading: where the phone is, and how exact that is (metres, 68% likely).
class GpsFix {
  const GpsFix({required this.latitude, required this.longitude, this.accuracyM});
  final double latitude;
  final double longitude;
  final double? accuracyM;
}

/// Why no GPS reading could be taken.
enum LocationProblem {
  /// Location (GPS) is switched off in the phone's settings.
  serviceOff,

  /// The user said no; the app may ask again.
  denied,

  /// The user said "don't ask again"; only the phone's app settings can change it.
  deniedForever,

  /// No reading in time (e.g. indoors).
  timeout,
}

class LocationFailure implements Exception {
  const LocationFailure(this.problem);
  final LocationProblem problem;
  @override
  String toString() => 'LocationFailure: $problem';
}

/// The phone's location, read only at a moment the user is using it (privacy decision D8:
/// no tracking): making a report, sorting evacuation centres by distance, or SOS
/// "share my location by SMS". The reading stays on the phone unless it is part of a
/// report. The app asks for "while using the app" permission only.
abstract class LocationProvider {
  /// Ask for permission if needed, then take one reading. Throws LocationFailure.
  Future<GpsFix> currentFix();

  /// One reading, but only if location is on and already allowed: never asks, never
  /// throws. Null otherwise (e.g. to sort centres by distance only when that is allowed).
  Future<GpsFix?> fixIfAllowed();

  /// Open the phone's settings page that can fix [problem].
  Future<void> openSettings(LocationProblem problem);
}

class GeolocatorLocationProvider implements LocationProvider {
  @override
  Future<GpsFix> currentFix() async {
    if (!await Geolocator.isLocationServiceEnabled()) throw const LocationFailure(LocationProblem.serviceOff);
    var permission = await Geolocator.checkPermission();
    if (permission == LocationPermission.denied) permission = await Geolocator.requestPermission();
    if (permission == LocationPermission.denied) throw const LocationFailure(LocationProblem.denied);
    if (permission == LocationPermission.deniedForever) throw const LocationFailure(LocationProblem.deniedForever);
    try {
      final position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(accuracy: LocationAccuracy.high, timeLimit: Duration(seconds: 30)),
      );
      return GpsFix(latitude: position.latitude, longitude: position.longitude, accuracyM: position.accuracy);
    } on Exception {
      // Timed out (e.g. indoors): the last known position is better than nothing; the
      // user sees its accuracy and can move the pin.
      final last = await Geolocator.getLastKnownPosition();
      if (last == null) throw const LocationFailure(LocationProblem.timeout);
      return GpsFix(latitude: last.latitude, longitude: last.longitude, accuracyM: last.accuracy);
    }
  }

  @override
  Future<GpsFix?> fixIfAllowed() async {
    try {
      if (!await Geolocator.isLocationServiceEnabled()) return null;
      final permission = await Geolocator.checkPermission(); // checks only, never asks
      if (permission != LocationPermission.whileInUse && permission != LocationPermission.always) return null;
      return await currentFix();
    } on Object {
      return null;
    }
  }

  @override
  Future<void> openSettings(LocationProblem problem) async {
    if (problem == LocationProblem.serviceOff) {
      await Geolocator.openLocationSettings();
    } else {
      await Geolocator.openAppSettings();
    }
  }
}

/// Where report photos come from: the camera or the gallery. Returns the original image
/// bytes; PhotoProcessor then shrinks them and removes EXIF.
abstract class PhotoSource {
  /// One new photo from the camera, or null if the user cancelled.
  Future<Uint8List?> takePhoto();

  /// Up to [max] photos from the gallery (empty if cancelled).
  Future<List<Uint8List>> pickFromGallery(int max);
}

class ImagePickerPhotoSource implements PhotoSource {
  final _picker = ImagePicker();

  @override
  Future<Uint8List?> takePhoto() async {
    final file = await _picker.pickImage(source: ImageSource.camera, requestFullMetadata: false);
    return file?.readAsBytes();
  }

  @override
  Future<List<Uint8List>> pickFromGallery(int max) async {
    if (max <= 0) return [];
    // pickMultiImage needs a limit of at least 2.
    final files = max == 1
        ? [?await _picker.pickImage(source: ImageSource.gallery, requestFullMetadata: false)]
        : await _picker.pickMultiImage(limit: max, requestFullMetadata: false);
    return [for (final f in files.take(max)) await f.readAsBytes()];
  }
}
