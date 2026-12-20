import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import '../alerts/alerts_repository.dart';
import '../alerts/models/ward.dart';
import 'qr_scan_screen.dart';
import 'server_section.dart';
import 'server_settings.dart';
import 'server_strings.dart';
import 'settings_store.dart';

/// Choose language and wards. Shown on first launch, and later from the settings icon.
/// At the bottom: "Advanced" with the server address (also on first launch, because the
/// wards can only be loaded once the app can reach a server).
class SetupScreen extends StatefulWidget {
  const SetupScreen({
    super.key,
    required this.repository,
    required this.onSaved,
    this.initial,
    this.notice,
    this.server,
    this.scanner,
  });

  final AlertsRepository repository;
  final ValueChanged<UserSettings> onSaved;

  /// The current settings when opened from the settings icon; null on first launch.
  final UserSettings? initial;

  /// Shown at the top, e.g. "a ward you chose is no longer offered".
  final String? notice;

  /// The server address setting. Null hides the Advanced section (e.g. in older tests).
  final ServerSettings? server;

  /// Reads a QR code (default: the camera). Tests pass a fake.
  final QrScanner? scanner;

  @override
  State<SetupScreen> createState() => _SetupScreenState();
}

class _SetupScreenState extends State<SetupScreen> {
  late AppLanguage _language = widget.initial?.language ?? AppLanguage.ne;
  late final Set<int> _selected = {...?widget.initial?.wardIds};
  List<Ward>? _wards;
  AppException? _error;
  final _scroll = ScrollController();

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    _loadWards();
  }

  /// [onlyOffered]: after a server change, forget chosen wards the new server does not offer.
  Future<void> _loadWards({bool onlyOffered = false}) async {
    setState(() => _error = null);
    try {
      final wards = await widget.repository.fetchWards();
      if (!mounted) return;
      setState(() {
        _wards = wards;
        if (onlyOffered) _selected.retainAll({for (final w in wards) w.id});
      });
    } on AppException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  /// After switching servers: load the wards again from the new server and scroll up to
  /// them, so the next step (choose a ward) is in view.
  Future<void> _serverChanged() async {
    setState(() => _wards = null); // shows the spinner while the new server answers
    await _loadWards(onlyOffered: true);
    if (mounted && _scroll.hasClients) {
      await _scroll.animateTo(0, duration: const Duration(milliseconds: 300), curve: Curves.easeOut);
    }
  }

  @override
  Widget build(BuildContext context) {
    final strings = AppStrings(_language);
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: Text(widget.initial == null ? strings.setupTitle : strings.settings)),
      body: ListView(
        controller: _scroll,
        padding: const EdgeInsets.all(16),
        children: [
          if (widget.notice != null) ...[
            Card(
              key: const Key('setup.notice'),
              color: const Color(0xFFFEF3C7),
              child: Padding(padding: const EdgeInsets.all(12), child: Text(widget.notice!)),
            ),
            const SizedBox(height: 16),
          ],
          Text(strings.chooseLanguage, style: text.titleMedium),
          const SizedBox(height: 8),
          SegmentedButton<AppLanguage>(
            segments: const [
              ButtonSegment(value: AppLanguage.ne, label: Text('नेपाली')),
              ButtonSegment(value: AppLanguage.en, label: Text('English')),
            ],
            selected: {_language},
            onSelectionChanged: (s) => setState(() => _language = s.first),
          ),
          const SizedBox(height: 24),
          Text(strings.chooseWards, style: text.titleMedium),
          const SizedBox(height: 8),
          ..._wardList(strings),
          const SizedBox(height: 16),
          Text(strings.privacyNote, style: text.bodySmall),
          if (widget.server case final server?) ...[
            const SizedBox(height: 16),
            if (server.isLanDemo) LanDemoLabel(language: _language),
            ServerAddressSection(
              // Keyed: the ward list above changes length while it reloads, and without a
              // key the section would lose its state (it would close and forget its message).
              key: const ValueKey('settings.serverSection'),
              server: server,
              language: _language,
              onChanged: _serverChanged,
              scanner: widget.scanner ?? scanServerQr,
            ),
          ],
        ],
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: FilledButton(
            onPressed: _selected.isEmpty
                ? null
                : () => widget.onSaved(UserSettings(language: _language, wardIds: _selected.toList()..sort())),
            child: Text(_selected.isEmpty ? strings.pickAWard : strings.save),
          ),
        ),
      ),
    );
  }

  List<Widget> _wardList(AppStrings strings) {
    final wards = _wards;
    if (_error != null) {
      return [
        Text(strings.errorMessage(_error!)),
        if (widget.server != null)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(ServerStrings(_language).cannotLoadHint, key: const Key('setup.serverHint')),
          ),
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton.icon(onPressed: _loadWards, icon: const Icon(Icons.refresh), label: Text(strings.retry)),
        ),
      ];
    }
    if (wards == null) return const [Center(child: CircularProgressIndicator())];
    final sources = {
      for (final w in wards)
        if (!w.isSimulated && w.sourceName.isNotEmpty) strings.boundarySource(w.sourceName, w.licence),
    };
    return [
      for (final ward in wards)
        CheckboxListTile(
          value: _selected.contains(ward.id),
          onChanged: (on) => setState(() => on == true ? _selected.add(ward.id) : _selected.remove(ward.id)),
          title: Text(ward.name(_language)),
          // Demo wards are labelled so nobody thinks they are real boundaries.
          subtitle: ward.isSimulated
              ? Text(strings.demoWard, style: const TextStyle(color: Color(0xFFB45309), fontWeight: FontWeight.bold))
              : null,
        ),
      for (final source in sources)
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
          child: Text(source, key: const Key('setup.boundarySource'), style: Theme.of(context).textTheme.bodySmall),
        ),
    ];
  }
}
