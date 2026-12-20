import '../auth/auth_session.dart';
import 'device_inputs.dart';
import 'outbox_sender.dart';
import 'photo_processor.dart';
import 'reports_repository.dart';

/// Everything the report screens need, in one place. main.dart builds the real ones; the
/// on-phone integration test swaps the GPS and camera for fakes.
class ReportingServices {
  const ReportingServices({
    required this.auth,
    required this.repository,
    required this.sender,
    required this.location,
    required this.photos,
    required this.processor,
    this.simulateReports = false,
    this.showMap = true,
  });

  final AuthSession auth;
  final ReportsRepository repository;
  final OutboxSender sender;
  final LocationProvider location;
  final PhotoSource photos;
  final PhotoProcessor processor;

  /// Send reports as SIMULATED (demo). Only the automated test turns this on.
  final bool simulateReports;

  /// False in widget tests (the map loads tiles from the internet).
  final bool showMap;
}
