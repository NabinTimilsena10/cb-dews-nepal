import 'dart:math';

import 'report_models.dart';

/// The description must say something useful, but stay short (typing in an emergency).
const minDescriptionLength = 10;
const maxDescriptionLength = 500;

/// At most this many photos per report (the server's limit too).
const maxPhotos = 3;

enum DescriptionProblem { tooShort, tooLong }

DescriptionProblem? checkDescription(String text) {
  final length = text.trim().length;
  if (length < minDescriptionLength) return DescriptionProblem.tooShort;
  if (length > maxDescriptionLength) return DescriptionProblem.tooLong;
  return null;
}

/// A finished report, ready to send (or waiting in the outbox). Photos are kept apart,
/// as files in the outbox (see outbox.dart).
class ReportDraft {
  const ReportDraft({
    required this.clientRef,
    required this.hazard,
    required this.description,
    required this.latitude,
    required this.longitude,
    required this.observedAt,
    this.accuracyM,
    this.locationAdjusted = false,
    this.isSimulated = false,
  });

  /// A random id made on the phone. If the network drops after the server saved the report,
  /// the outbox sends it again with the same id, and the server returns the saved report
  /// instead of creating a second one.
  final String clientRef;
  final ReportHazard hazard;
  final String description;
  final double latitude;
  final double longitude;

  /// How exact the GPS point is, in metres. Not sent if the pin was moved by hand.
  final double? accuracyM;
  final bool locationAdjusted;

  /// When the citizen made the report (not when the outbox finally sent it).
  final DateTime observedAt;

  /// Demo / test report: the server labels it SIMULATED. Only the automated test sets this.
  final bool isSimulated;

  /// The form fields of POST /api/reports/ (multipart). Photos are added separately.
  Map<String, String> toFields() => {
        'hazard_type': hazard.apiValue,
        'description': description.trim(),
        // 6 decimals = about 10 cm: the point as chosen, without false precision.
        'latitude': latitude.toStringAsFixed(6),
        'longitude': longitude.toStringAsFixed(6),
        if (!locationAdjusted && accuracyM != null) 'location_accuracy_m': accuracyM!.toStringAsFixed(1),
        'location_adjusted': '$locationAdjusted',
        'observed_at': observedAt.toUtc().toIso8601String(),
        'is_simulated': '$isSimulated',
        'client_ref': clientRef,
      };

  Map<String, Object?> toJson() => {
        'client_ref': clientRef,
        'hazard': hazard.apiValue,
        'description': description,
        'latitude': latitude,
        'longitude': longitude,
        'accuracy_m': accuracyM,
        'location_adjusted': locationAdjusted,
        'observed_at': observedAt.toUtc().toIso8601String(),
        'is_simulated': isSimulated,
      };

  factory ReportDraft.fromJson(Map<String, dynamic> json) => ReportDraft(
        clientRef: json['client_ref'] as String,
        hazard: ReportHazard.fromApi(json['hazard']),
        description: json['description'] as String,
        latitude: (json['latitude'] as num).toDouble(),
        longitude: (json['longitude'] as num).toDouble(),
        accuracyM: (json['accuracy_m'] as num?)?.toDouble(),
        locationAdjusted: json['location_adjusted'] as bool? ?? false,
        observedAt: DateTime.parse(json['observed_at'] as String),
        isSimulated: json['is_simulated'] as bool? ?? false,
      );
}

/// A random UUID (version 4), e.g. "3f6c2a8e-0b7d-4f4e-9a51-2d8c7e1b9a10".
String newClientRef([Random? random]) {
  final r = random ?? Random.secure();
  final bytes = List<int>.generate(16, (_) => r.nextInt(256));
  bytes[6] = (bytes[6] & 0x0f) | 0x40; // version 4
  bytes[8] = (bytes[8] & 0x3f) | 0x80; // variant 10xx
  final hex = bytes.map((b) => b.toRadixString(16).padLeft(2, '0')).join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-'
      '${hex.substring(16, 20)}-${hex.substring(20)}';
}
