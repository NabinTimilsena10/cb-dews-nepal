import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import '../alerts/alerts_repository.dart';
import '../alerts/models/ward.dart';
import 'settings_store.dart';

/// Choose language and wards. Shown on first launch, and later from the settings icon.
class SetupScreen extends StatefulWidget {
  const SetupScreen({super.key, required this.repository, required this.onSaved, this.initial, this.notice});

  final AlertsRepository repository;
  final ValueChanged<UserSettings> onSaved;

  /// The current settings when opened from the settings icon; null on first launch.
  final UserSettings? initial;

  /// Shown at the top, e.g. "a ward you chose is no longer offered".
  final String? notice;

  @override
  State<SetupScreen> createState() => _SetupScreenState();
}

class _SetupScreenState extends State<SetupScreen> {
  late AppLanguage _language = widget.initial?.language ?? AppLanguage.ne;
  late final Set<int> _selected = {...?widget.initial?.wardIds};
  List<Ward>? _wards;
  AppException? _error;

  @override
  void initState() {
    super.initState();
    _loadWards();
  }

  Future<void> _loadWards() async {
    setState(() => _error = null);
    try {
      final wards = await widget.repository.fetchWards();
      if (mounted) setState(() => _wards = wards);
    } on AppException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final strings = AppStrings(_language);
    final text = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: Text(widget.initial == null ? strings.setupTitle : strings.settings)),
      body: ListView(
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
