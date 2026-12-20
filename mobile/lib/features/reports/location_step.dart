import 'dart:async';

import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import 'device_inputs.dart';
import 'report_models.dart';
import 'report_strings.dart';
import 'reports_repository.dart';

/// The location chosen for a report: the GPS reading, and the point actually sent
/// (different if the user moved the pin).
class ChosenLocation {
  const ChosenLocation({required this.gps, required this.latitude, required this.longitude, required this.adjusted});
  final GpsFix gps;
  final double latitude;
  final double longitude;
  final bool adjusted;
}

/// The ward preview under the map.
sealed class WardPreview {
  const WardPreview();
}

class WardChecking extends WardPreview {
  const WardChecking();
}

class WardFound extends WardPreview {
  const WardFound(this.ward);
  final WardAtPoint ward;
}

/// No pilot ward contains the point (it may be in another, non-pilot ward).
class WardOutsidePilot extends WardPreview {
  const WardOutsidePilot();
}

/// Could not ask the server (offline); the server decides when the report arrives.
class WardUnknown extends WardPreview {
  const WardUnknown();
}

/// Step 3 of the report: take one GPS reading (after a one-sentence reason), show its
/// accuracy, and let the user correct the point on a small map. The pin stays in the
/// middle and the map moves under it, which is easier on a small touch screen than
/// dragging a tiny pin.
class LocationStep extends StatefulWidget {
  const LocationStep({
    super.key,
    required this.language,
    required this.provider,
    required this.repository,
    required this.value,
    required this.onChanged,
    this.showMap = true,
  });

  final AppLanguage language;
  final LocationProvider provider;
  final ReportsRepository repository;
  final ChosenLocation? value;
  final ValueChanged<ChosenLocation> onChanged;

  /// False in widget tests (the map would load tiles from the internet).
  final bool showMap;

  @override
  State<LocationStep> createState() => _LocationStepState();
}

class _LocationStepState extends State<LocationStep> {
  // A new map (and controller) is made after each GPS reading, centred on it.
  var _map = MapController();
  bool _locating = false;
  LocationProblem? _problem;
  WardPreview? _ward;
  Timer? _wardDebounce;
  int _wardRequest = 0; // only the newest answer is shown

  static const _zoom = 17.0;
  static const _poorAccuracyM = 100.0;

  ReportStrings get _s => ReportStrings(widget.language);

  @override
  void initState() {
    super.initState();
    final value = widget.value;
    if (value != null) _lookUpWard(value.latitude, value.longitude, wait: false);
  }

  @override
  void dispose() {
    _wardDebounce?.cancel();
    super.dispose();
  }

  Future<void> _locate() async {
    setState(() {
      _locating = true;
      _problem = null;
    });
    try {
      final fix = await widget.provider.currentFix();
      if (!mounted) return;
      final chosen = ChosenLocation(gps: fix, latitude: fix.latitude, longitude: fix.longitude, adjusted: false);
      _map = MapController();
      widget.onChanged(chosen);
      _lookUpWard(fix.latitude, fix.longitude, wait: false);
    } on LocationFailure catch (e) {
      if (mounted) setState(() => _problem = e.problem);
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  void _moved(LatLng point) {
    final value = widget.value;
    if (value == null) return;
    widget.onChanged(ChosenLocation(gps: value.gps, latitude: point.latitude, longitude: point.longitude, adjusted: true));
    _lookUpWard(point.latitude, point.longitude, wait: true);
  }

  void _backToGps() {
    final value = widget.value;
    if (value == null) return;
    final gps = value.gps;
    _map.move(LatLng(gps.latitude, gps.longitude), _map.camera.zoom);
    widget.onChanged(ChosenLocation(gps: gps, latitude: gps.latitude, longitude: gps.longitude, adjusted: false));
    _lookUpWard(gps.latitude, gps.longitude, wait: false);
  }

  /// Ask the server which ward the point is in. While the map is moving, wait until it stops.
  void _lookUpWard(double lat, double lng, {required bool wait}) {
    _wardDebounce?.cancel();
    final request = ++_wardRequest;
    setState(() => _ward = const WardChecking());
    _wardDebounce = Timer(wait ? const Duration(milliseconds: 700) : Duration.zero, () async {
      WardPreview preview;
      try {
        final ward = await widget.repository.wardAt(lat, lng);
        preview = ward != null && ward.isPilot ? WardFound(ward) : const WardOutsidePilot();
      } on AppException {
        preview = const WardUnknown();
      }
      if (mounted && request == _wardRequest) setState(() => _ward = preview);
    });
  }

  @override
  Widget build(BuildContext context) {
    final s = _s;
    final value = widget.value;
    final theme = Theme.of(context);
    final top = <Widget>[
      Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.privacy_tip_outlined, color: theme.colorScheme.primary),
          const SizedBox(width: 8),
          Expanded(child: Text(s.locationReason)),
        ],
      ),
      const SizedBox(height: 12),
      if (value == null || _locating)
        FilledButton.icon(
          key: const Key('report.useLocation'),
          onPressed: _locating ? null : _locate,
          icon: _locating
              ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
              : const Icon(Icons.my_location),
          label: Text(_locating ? s.findingLocation : s.useMyLocation),
        ),
      if (_problem != null) _ProblemBox(problem: _problem!, strings: s, onOpenSettings: _openSettings, onRetry: _locate),
      if (value != null && !_locating) ...[
        _AccuracyLine(value: value, strings: s, poorAboveM: _poorAccuracyM),
        const SizedBox(height: 4),
        if (widget.showMap) Text(s.dragHint, style: theme.textTheme.bodySmall),
      ],
    ];

    return Padding(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          ...top,
          if (value != null && !_locating) ...[
            const SizedBox(height: 8),
            if (widget.showMap)
              Expanded(child: ClipRRect(borderRadius: BorderRadius.circular(12), child: _buildMap(value)))
            else
              const Spacer(),
            const SizedBox(height: 8),
            _WardLine(preview: _ward, strings: s, language: widget.language),
            Wrap(
              spacing: 8,
              children: [
                TextButton.icon(onPressed: _locate, icon: const Icon(Icons.gps_fixed), label: Text(s.updateLocation)),
                if (value.adjusted && widget.showMap)
                  TextButton.icon(onPressed: _backToGps, icon: const Icon(Icons.undo), label: Text(s.backToGps)),
              ],
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildMap(ChosenLocation value) {
    final gps = LatLng(value.gps.latitude, value.gps.longitude);
    final accuracy = value.gps.accuracyM;
    return Stack(
      alignment: Alignment.center,
      children: [
        FlutterMap(
          key: ObjectKey(_map), // a new reading makes a new map, centred on it
          mapController: _map,
          options: MapOptions(
            initialCenter: LatLng(value.latitude, value.longitude),
            initialZoom: _zoom,
            minZoom: 12,
            maxZoom: 19,
            interactionOptions: const InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate),
            onPositionChanged: (camera, hasGesture) {
              if (hasGesture) _moved(camera.center);
            },
          ),
          children: [
            TileLayer(
              urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
              userAgentPackageName: 'np.cbdews.cb_dews_nepal', // OSM asks apps to identify themselves
            ),
            if (accuracy != null)
              CircleLayer(circles: [
                CircleMarker(
                  point: gps,
                  radius: accuracy,
                  useRadiusInMeter: true,
                  color: Colors.blue.withValues(alpha: 0.15),
                  borderColor: Colors.blue,
                  borderStrokeWidth: 1,
                ),
              ]),
            SimpleAttributionLayer(builder: (_) => const Text('© OpenStreetMap contributors')),
          ],
        ),
        // The pin: its tip is the middle of the map, which is the point that is sent.
        const IgnorePointer(
          child: Padding(
            padding: EdgeInsets.only(bottom: 40),
            child: Icon(Icons.location_pin, size: 44, color: Color(0xFFC62828)),
          ),
        ),
      ],
    );
  }

  void _openSettings() {
    final problem = _problem;
    if (problem != null) widget.provider.openSettings(problem);
  }
}

class _AccuracyLine extends StatelessWidget {
  const _AccuracyLine({required this.value, required this.strings, required this.poorAboveM});
  final ChosenLocation value;
  final ReportStrings strings;
  final double poorAboveM;

  @override
  Widget build(BuildContext context) {
    final accuracy = value.gps.accuracyM;
    final poor = accuracy == null || accuracy > poorAboveM;
    final color = poor ? Colors.orange.shade900 : Colors.green.shade800;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(children: [
          Icon(poor ? Icons.gps_not_fixed : Icons.gps_fixed, color: color, size: 20),
          const SizedBox(width: 6),
          Expanded(
            child: Text(
              accuracy == null ? strings.accuracyUnknown : strings.accuracy(accuracy),
              key: const Key('report.accuracy'),
              style: TextStyle(color: color, fontWeight: FontWeight.bold),
            ),
          ),
        ]),
        if (poor && !value.adjusted) Text(strings.accuracyPoor),
        if (value.adjusted) Text(strings.pinMoved, key: const Key('report.pinMoved')),
      ],
    );
  }
}

class _WardLine extends StatelessWidget {
  const _WardLine({required this.preview, required this.strings, required this.language});
  final WardPreview? preview;
  final ReportStrings strings;
  final AppLanguage language;

  @override
  Widget build(BuildContext context) {
    return switch (preview) {
      null => const SizedBox.shrink(),
      WardChecking() => Text(strings.wardChecking),
      WardFound(:final ward) => Row(children: [
          const Icon(Icons.home_work_outlined, size: 20),
          const SizedBox(width: 6),
          Expanded(
            child: Text(
              strings.ward(ward.name(language)) + (ward.isSimulated ? ' (DEMO)' : ''),
              key: const Key('report.ward'),
              style: const TextStyle(fontWeight: FontWeight.bold),
            ),
          ),
        ]),
      WardOutsidePilot() => _Warning(text: strings.outsidePilot, key: const Key('report.outsidePilot')),
      WardUnknown() => Text(strings.wardUnknown),
    };
  }
}

class _Warning extends StatelessWidget {
  const _Warning({super.key, required this.text});
  final String text;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(color: Colors.amber.shade100, borderRadius: BorderRadius.circular(8)),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(Icons.warning_amber, color: Colors.orange.shade900),
          const SizedBox(width: 8),
          Expanded(child: Text(text)),
        ]),
      );
}

class _ProblemBox extends StatelessWidget {
  const _ProblemBox({required this.problem, required this.strings, required this.onOpenSettings, required this.onRetry});
  final LocationProblem problem;
  final ReportStrings strings;
  final VoidCallback onOpenSettings;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final needsSettings = problem == LocationProblem.serviceOff || problem == LocationProblem.deniedForever;
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          _Warning(text: strings.locationProblem(problem)),
          if (needsSettings)
            TextButton.icon(onPressed: onOpenSettings, icon: const Icon(Icons.settings), label: Text(strings.openSettings)),
          TextButton.icon(onPressed: onRetry, icon: const Icon(Icons.refresh), label: Text(AppStrings(strings.language).retry)),
        ],
      ),
    );
  }
}
