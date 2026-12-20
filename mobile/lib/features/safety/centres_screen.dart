import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import '../../core/phone_actions.dart';
import '../offline/offline_bundle.dart';
import '../offline/offline_content.dart';
import '../reports/device_inputs.dart';
import '../reports/report_strings.dart';
import 'contacts_screen.dart';
import 'safety_strings.dart';
import 'saved_status.dart';

/// A centre and how far it is from the user (null if the location is not known).
typedef CentreDistance = ({EvacuationCentre centre, double? metres});

/// Nearest first when [from] is known. Otherwise centres in the user's wards first, then
/// by name. Pure, so it is easy to test.
List<CentreDistance> orderCentres(
  List<EvacuationCentre> centres, {
  LatLng? from,
  List<int> myWards = const [],
  AppLanguage language = AppLanguage.en,
}) {
  const distance = Distance();
  final list = [
    for (final c in centres) (centre: c, metres: from == null ? null : distance.as(LengthUnit.Meter, from, c.location)),
  ];
  int mine(EvacuationCentre c) => myWards.contains(c.wardId) ? 0 : 1;
  list.sort((a, b) {
    if (a.metres != null && b.metres != null) return a.metres!.compareTo(b.metres!);
    final byWard = mine(a.centre) - mine(b.centre);
    return byWard != 0 ? byWard : a.centre.name(language).compareTo(b.centre.name(language));
  });
  return list;
}

/// Evacuation centres on a map (the user's wards highlighted) and in a list, nearest first
/// when location is allowed. The location is read on the phone only and never sent or stored.
class CentresScreen extends StatefulWidget {
  const CentresScreen({
    super.key,
    required this.content,
    required this.language,
    required this.phone,
    required this.location,
    this.wardIds = const [],
    this.leading,
    this.actions = const [],
    this.showMap = true,
  });

  final OfflineContent content;
  final AppLanguage language;
  final PhoneActions phone;
  final LocationProvider location;

  /// The user's wards, highlighted on the map.
  final List<int> wardIds;
  final Widget? leading;
  final List<Widget> actions;

  /// False in widget tests (the map loads tiles from the internet).
  final bool showMap;

  @override
  State<CentresScreen> createState() => _CentresScreenState();
}

class _CentresScreenState extends State<CentresScreen> {
  GpsFix? _fix;
  bool _locating = false;

  @override
  void initState() {
    super.initState();
    // Sort by distance only if location is already allowed: never ask on opening the tab.
    widget.location.fixIfAllowed().then((fix) {
      if (mounted && fix != null) setState(() => _fix = fix);
    });
  }

  /// The user tapped "Sort by distance": ask for permission if needed.
  Future<void> _locate() async {
    setState(() => _locating = true);
    try {
      final fix = await widget.location.currentFix();
      if (mounted) setState(() => _fix = fix);
    } on LocationFailure catch (e) {
      if (!mounted) return;
      final reportStrings = ReportStrings(widget.language);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(
        content: Text(reportStrings.locationProblem(e.problem)),
        action: e.problem == LocationProblem.timeout
            ? null
            : SnackBarAction(label: reportStrings.openSettings, onPressed: () => widget.location.openSettings(e.problem)),
      ));
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = SafetyStrings(widget.language);
    return Scaffold(
      appBar: AppBar(title: Text(s.centresTitle), leading: widget.leading, actions: widget.actions),
      body: ListenableBuilder(
        listenable: widget.content,
        builder: (context, _) {
          final fix = _fix;
          final here = fix == null ? null : LatLng(fix.latitude, fix.longitude);
          final ordered = orderCentres(widget.content.centres, from: here, myWards: widget.wardIds, language: widget.language);
          final offline = widget.content.lastError is NetworkException;
          return Column(
            children: [
              SavedStatus(content: widget.content, strings: s),
              Expanded(
                child: RefreshIndicator(
                  onRefresh: widget.content.refresh,
                  child: ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(12),
                    children: [
                      if (widget.showMap && (widget.content.wards.isNotEmpty || ordered.isNotEmpty)) ...[
                        SizedBox(
                          height: 260,
                          child: ClipRRect(borderRadius: BorderRadius.circular(8), child: _map(here, offline: offline)),
                        ),
                        const SizedBox(height: 12),
                      ],
                      // My wards with no verified centre: said plainly, never left blank.
                      for (final w in _myWardsWithoutCentres())
                        Card(
                          key: Key('centres.noVerified.${w.id}'),
                          color: const Color(0xFFFEF3C7),
                          margin: const EdgeInsets.only(bottom: 8),
                          child: ListTile(
                            leading: const Icon(Icons.info_outline),
                            title: Text(s.noCentresInWard(w.name(widget.language))),
                          ),
                        ),
                      if (ordered.isEmpty)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 48),
                          child: Text(
                            widget.content.origin == ContentOrigin.builtIn ? s.notDownloaded : s.noCentres,
                            textAlign: TextAlign.center,
                          ),
                        )
                      else if (here != null)
                        Row(children: [
                          const Icon(Icons.near_me, size: 18),
                          const SizedBox(width: 6),
                          Expanded(child: Text(s.nearestFirst, style: Theme.of(context).textTheme.bodySmall)),
                        ])
                      else
                        Align(
                          alignment: Alignment.centerLeft,
                          child: OutlinedButton.icon(
                            key: const Key('centres.sortByDistance'),
                            onPressed: _locating ? null : _locate,
                            icon: _locating
                                ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                                : const Icon(Icons.near_me_outlined),
                            label: Text(s.sortByDistance),
                          ),
                        ),
                      const SizedBox(height: 8),
                      for (final item in ordered) _centreTile(item, s),
                      for (final source in _boundarySources(s))
                        Padding(
                          padding: const EdgeInsets.only(top: 8),
                          child: Text(source, key: const Key('centres.boundarySource'), style: Theme.of(context).textTheme.bodySmall),
                        ),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }

  /// Background tiles from OpenStreetMap. Tiles already viewed are cached on the phone by
  /// flutter_map (no bulk download: the OSM tile policy forbids it). With no connection,
  /// tiles that are not cached are left out (silenceExceptions) and the plain background
  /// shows through; the ward outlines and centre markers are drawn strongly enough to stand
  /// out on it, and a notice says that only the background needs internet.
  Widget _map(LatLng? here, {required bool offline}) {
    final s = SafetyStrings(widget.language);
    final wards = widget.content.wards;
    final centres = widget.content.centres;
    final points = [for (final w in wards) ...w.rings.expand((r) => r), for (final c in centres) c.location];
    final mine = Theme.of(context).colorScheme.primary;
    return Stack(
      children: [
        FlutterMap(
          key: const Key('centres.map'),
          options: MapOptions(
            backgroundColor: _plainBackground,
            initialCameraFit: points.length > 1
                ? CameraFit.bounds(bounds: LatLngBounds.fromPoints(points), padding: const EdgeInsets.all(24))
                : null,
            initialCenter: points.firstOrNull ?? const LatLng(28.21, 83.98), // Pokhara
            initialZoom: 14,
            interactionOptions: const InteractionOptions(flags: InteractiveFlag.all & ~InteractiveFlag.rotate),
          ),
          children: [
            TileLayer(
              urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
              userAgentPackageName: 'np.cbdews.cb_dews_nepal', // OSM asks apps to identify themselves
              // A tile that cannot be loaded (offline, not cached) is left empty, not an error.
              tileProvider: NetworkTileProvider(silenceExceptions: true),
            ),
            PolygonLayer(polygons: [
              for (final w in wards)
                for (final ring in w.rings)
                  Polygon(
                    points: ring,
                    color: widget.wardIds.contains(w.id) ? mine.withValues(alpha: 0.25) : Colors.blueGrey.withValues(alpha: 0.10),
                    borderColor: widget.wardIds.contains(w.id) ? mine : Colors.blueGrey.shade700,
                    borderStrokeWidth: widget.wardIds.contains(w.id) ? 3.5 : 2,
                  ),
            ]),
            MarkerLayer(markers: [
              for (final c in centres)
                Marker(
                  point: c.location,
                  width: 40,
                  height: 40,
                  child: GestureDetector(
                    onTap: () => _showCentre(c, null, s),
                    // A white disc with a dark border: visible on map tiles and on the plain background.
                    child: Container(
                      key: Key('centres.marker.${c.id}'),
                      decoration: BoxDecoration(
                        color: Colors.white,
                        shape: BoxShape.circle,
                        border: Border.all(color: Colors.green.shade900, width: 2),
                        boxShadow: const [BoxShadow(blurRadius: 3, color: Colors.black26)],
                      ),
                      child: Icon(Icons.night_shelter, size: 24, color: Colors.green.shade800),
                    ),
                  ),
                ),
              if (here != null)
                Marker(point: here, width: 24, height: 24, child: const Icon(Icons.my_location, color: Colors.blue)),
            ]),
            SimpleAttributionLayer(builder: (_) => const Text('© OpenStreetMap contributors')),
          ],
        ),
        if (offline)
          Positioned(
            top: 8,
            left: 8,
            right: 8,
            child: Container(
              key: const Key('centres.mapOffline'),
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: 0.92),
                borderRadius: BorderRadius.circular(6),
                border: Border.all(color: Colors.amber.shade700),
              ),
              child: Row(
                children: [
                  Icon(Icons.cloud_off, size: 18, color: Colors.brown.shade800),
                  const SizedBox(width: 6),
                  Expanded(child: Text(s.mapNeedsInternet, style: Theme.of(context).textTheme.bodySmall)),
                ],
              ),
            ),
          ),
      ],
    );
  }

  /// The user's real wards that have no open, verified (not SIMULATED) centre.
  List<MapWard> _myWardsWithoutCentres() {
    final covered = {for (final c in widget.content.centres) if (!c.isSimulated) c.wardId};
    return [
      for (final w in widget.content.wards)
        if (widget.wardIds.contains(w.id) && !w.isSimulated && !covered.contains(w.id)) w,
    ];
  }

  /// "Ward boundaries: OpenStreetMap (licence)", once per source: the attribution the licence asks for.
  Set<String> _boundarySources(SafetyStrings s) => {
        for (final w in widget.content.wards)
          if (!w.isSimulated && w.sourceName.isNotEmpty) s.boundarySource(w.sourceName, w.licence),
      };

  /// Shown where no map tile is available (offline and not cached): light, so outlines stand out.
  static const _plainBackground = Color(0xFFF1F3EE);

  Widget _centreTile(CentreDistance item, SafetyStrings s) {
    final c = item.centre;
    final inMyWard = widget.wardIds.contains(c.wardId);
    final details = [
      s.capacity(c.capacity),
      if (item.metres != null) s.distance(item.metres!),
      if (inMyWard) s.yourWard,
    ];
    return Card(
      key: Key('centre.${c.id}'),
      margin: const EdgeInsets.only(bottom: 8),
      child: ListTile(
        leading: Icon(Icons.night_shelter, color: Colors.green.shade800, size: 32),
        title: Text(c.name(widget.language)),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(details.join(' · ')),
            if (!c.isSimulated && c.sourceName.isNotEmpty) Text(s.centreVerifiedBy(c.sourceName, c.verifiedOn)),
            if (c.isSimulated) _DemoTag(text: s.demo),
          ],
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => _showCentre(c, item.metres, s),
      ),
    );
  }

  void _showCentre(EvacuationCentre c, double? metres, SafetyStrings s) {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      builder: (sheetContext) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(c.name(widget.language), style: Theme.of(sheetContext).textTheme.titleLarge),
              if (c.isSimulated) _DemoTag(text: s.demo),
              const SizedBox(height: 8),
              Text([s.capacity(c.capacity), if (metres != null) s.distance(metres)].join(' · ')),
              if (!c.isSimulated && c.sourceName.isNotEmpty) Text(s.centreVerifiedBy(c.sourceName, c.verifiedOn)),
              if (c.facilities.trim().isNotEmpty) ...[
                const SizedBox(height: 8),
                Text('${s.facilities}: ${c.facilities}'),
              ],
              if (c.contactPhone.trim().isNotEmpty) ...[
                const SizedBox(height: 12),
                CallButton(phoneNumber: c.contactPhone, label: s.callCentre, phone: widget.phone, language: widget.language),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _DemoTag extends StatelessWidget {
  const _DemoTag({required this.text});
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 4),
        child: Align(
          alignment: Alignment.centerLeft,
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
            decoration: BoxDecoration(color: Colors.purple.shade50, border: Border.all(color: Colors.purple.shade300)),
            child: Text(text, style: TextStyle(color: Colors.purple.shade900, fontWeight: FontWeight.bold, fontSize: 12)),
          ),
        ),
      );
}
