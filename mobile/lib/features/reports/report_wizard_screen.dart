import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../../core/language.dart';
import '../offline/offline_bundle.dart';
import '../safety/safety_strings.dart';
import 'location_step.dart';
import 'outbox.dart';
import 'outbox_sender.dart';
import 'photo_processor.dart';
import 'report_draft.dart';
import 'report_models.dart';
import 'report_strings.dart';
import 'reporting_services.dart';

/// How the wizard ended, so the app can say what happened and open My reports.
enum WizardOutcome {
  /// The server confirmed the report.
  sent,

  /// Saved on the phone; the outbox will send it (no network, server busy, rate limit...).
  queued,
}

/// "Report a hazard", one step per screen:
///   1 hazard type  2 short description  3 location  4 photos (optional)  5 check and send
/// Closes with a WizardOutcome, or null if the user left without sending.
class ReportWizardScreen extends StatefulWidget {
  const ReportWizardScreen({super.key, required this.services, required this.language, this.police});

  final ReportingServices services;
  final AppLanguage language;

  /// The police number from the emergency contacts data, for "If lives are in danger,
  /// call 100 first". Null: the note names no number.
  final EmergencyContact? police;

  @override
  State<ReportWizardScreen> createState() => _ReportWizardScreenState();
}

class _ReportWizardScreenState extends State<ReportWizardScreen> {
  static const _steps = 5;
  int _step = 0;

  ReportHazard? _hazard;
  final _description = TextEditingController();
  bool _showDescriptionError = false;
  ChosenLocation? _location;
  final List<ProcessedPhoto> _photos = [];
  bool _processingPhoto = false;
  bool _sending = false;
  List<String> _serverErrors = [];

  /// Why "Next" did not go on, shown above the buttons (a snackbar would cover them).
  String? _stepError;

  /// Fixed when the wizard opens: the time the citizen is reporting about.
  final DateTime _observedAt = DateTime.now();

  ReportStrings get _s => ReportStrings(widget.language);
  String get _emergencyNote => SafetyStrings(widget.language).emergencyNote(widget.police);

  @override
  void dispose() {
    _description.dispose();
    super.dispose();
  }

  bool get _hasInput => _hazard != null || _description.text.isNotEmpty || _location != null || _photos.isNotEmpty;

  String get _stepTitle => switch (_step) {
        0 => _s.stepHazard,
        1 => _s.stepDescription,
        2 => _s.stepLocation,
        3 => _s.stepPhotos,
        _ => _s.stepReview,
      };

  @override
  Widget build(BuildContext context) {
    final s = _s;
    return PopScope(
      canPop: !_hasInput || _sending,
      onPopInvokedWithResult: (didPop, _) async {
        if (didPop) return;
        if (_step > 0) {
          setState(() => _step--);
          return;
        }
        if (await _confirmLeave() && context.mounted) Navigator.of(context).pop();
      },
      child: Scaffold(
        appBar: AppBar(
          title: Text(s.reportHazard),
          bottom: PreferredSize(
            preferredSize: const Size.fromHeight(4),
            child: LinearProgressIndicator(value: (_step + 1) / _steps, minHeight: 4),
          ),
        ),
        body: SafeArea(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                child: Text(
                  '${AppStrings(widget.language).digits(_step + 1)}/${AppStrings(widget.language).digits(_steps)}  $_stepTitle',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
              ),
              if (widget.services.simulateReports)
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 4, 16, 0),
                  child: Text(s.demoReport, style: TextStyle(color: Colors.purple.shade800, fontWeight: FontWeight.bold)),
                ),
              Expanded(child: _buildStep()),
              if (_stepError != null)
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                  child: Text(
                    _stepError!,
                    key: const Key('report.stepError'),
                    style: TextStyle(color: Theme.of(context).colorScheme.error, fontWeight: FontWeight.bold),
                  ),
                ),
              _buildButtons(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStep() => switch (_step) {
        0 => _hazardStep(),
        1 => _descriptionStep(),
        2 => LocationStep(
            language: widget.language,
            provider: widget.services.location,
            repository: widget.services.repository,
            value: _location,
            showMap: widget.services.showMap,
            onChanged: (l) => setState(() {
              _location = l;
              _stepError = null;
            }),
          ),
        3 => _photosStep(),
        _ => _reviewStep(),
      };

  // --- Step 1: hazard type ---

  Widget _hazardStep() => ListView(
        padding: const EdgeInsets.all(16),
        children: [
          for (final hazard in ReportHazard.values)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: _HazardTile(
                key: Key('report.hazard.${hazard.apiValue}'),
                hazard: hazard,
                label: _s.hazard(hazard),
                selected: _hazard == hazard,
                onTap: () => setState(() {
                  _hazard = hazard;
                  _stepError = null;
                }),
              ),
            ),
          const SizedBox(height: 8),
          Text(_emergencyNote, style: Theme.of(context).textTheme.bodySmall),
        ],
      );

  // --- Step 2: description ---

  Widget _descriptionStep() {
    final problem = checkDescription(_description.text);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        TextField(
          key: const Key('report.description'),
          controller: _description,
          autofocus: true,
          minLines: 3,
          maxLines: 6,
          maxLength: maxDescriptionLength,
          textCapitalization: TextCapitalization.sentences,
          decoration: InputDecoration(
            labelText: _s.descriptionLabel,
            hintText: _s.descriptionHint,
            border: const OutlineInputBorder(),
            errorText: _showDescriptionError && problem != null ? _s.descriptionProblem(problem) : null,
          ),
          onChanged: (_) => setState(() {}),
        ),
      ],
    );
  }

  // --- Step 4: photos ---

  Widget _photosStep() {
    final s = _s;
    final full = _photos.length >= maxPhotos;
    final total = _photos.fold<int>(0, (sum, p) => sum + p.bytes.length);
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        _PrivacyLine(text: s.photosPrivacy),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(
            child: FilledButton.tonalIcon(
              key: const Key('report.camera'),
              onPressed: full || _processingPhoto ? null : () => _addPhotos(camera: true),
              icon: const Icon(Icons.photo_camera),
              label: Text(s.camera),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: FilledButton.tonalIcon(
              key: const Key('report.gallery'),
              onPressed: full || _processingPhoto ? null : () => _addPhotos(camera: false),
              icon: const Icon(Icons.photo_library),
              label: Text(s.gallery),
            ),
          ),
        ]),
        const SizedBox(height: 8),
        Text(full ? '${s.photoCount(_photos.length)} · ${s.photoLimit}' : s.photoCount(_photos.length)),
        if (_processingPhoto)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Row(children: [
              const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2)),
              const SizedBox(width: 12),
              Text(s.preparingPhoto),
            ]),
          ),
        for (final (i, photo) in _photos.indexed)
          Card(
            child: ListTile(
              key: Key('report.photo.$i'),
              leading: ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: Image.memory(photo.bytes, width: 56, height: 56, fit: BoxFit.cover, cacheWidth: 112),
              ),
              title: Text(s.photoSize(formatBytes(photo.originalBytes), formatBytes(photo.bytes.length))),
              trailing: IconButton(
                tooltip: s.removePhoto,
                icon: const Icon(Icons.delete_outline),
                onPressed: () => setState(() => _photos.removeAt(i)),
              ),
            ),
          ),
        if (_photos.isNotEmpty) Text(s.totalUpload(formatBytes(total)), key: const Key('report.totalSize')),
      ],
    );
  }

  Future<void> _addPhotos({required bool camera}) async {
    final source = widget.services.photos;
    final room = maxPhotos - _photos.length;
    final List<Uint8List> originals;
    try {
      originals = camera ? [?await source.takePhoto()] : await source.pickFromGallery(room);
    } on Object catch (e) {
      debugPrint('Photo picker failed: $e');
      _snack(_s.photoFailed);
      return;
    }
    if (originals.isEmpty || !mounted) return;
    setState(() => _processingPhoto = true);
    for (final original in originals.take(room)) {
      try {
        final processed = await widget.services.processor.process(original);
        if (mounted) setState(() => _photos.add(processed));
      } on PhotoProcessingException catch (e) {
        debugPrint('$e');
        _snack(_s.photoFailed);
      }
    }
    if (mounted) setState(() => _processingPhoto = false);
  }

  // --- Step 5: check and send ---

  Widget _reviewStep() {
    final s = _s;
    final location = _location!;
    final rows = <(IconData, String)>[
      (ReportStrings.hazardIcon(_hazard!), s.hazard(_hazard!)),
      (Icons.notes, _description.text.trim()),
      (
        Icons.place_outlined,
        '${location.latitude.toStringAsFixed(5)}, ${location.longitude.toStringAsFixed(5)}'
            '${location.adjusted ? ' · ${s.pinMoved}' : (location.gps.accuracyM != null ? ' · ±${location.gps.accuracyM!.round()} m' : '')}',
      ),
      (Icons.photo_library_outlined, _photos.isEmpty ? s.noPhotos : s.photoCount(_photos.length)),
    ];
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        for (final (icon, text) in rows)
          ListTile(contentPadding: EdgeInsets.zero, leading: Icon(icon), title: Text(text)),
        const Divider(),
        _PrivacyLine(text: s.photosPrivacy),
        const SizedBox(height: 8),
        Text(_emergencyNote, style: Theme.of(context).textTheme.bodySmall),
        if (_serverErrors.isNotEmpty) ...[
          const SizedBox(height: 12),
          Container(
            key: const Key('report.serverErrors'),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: Theme.of(context).colorScheme.errorContainer,
              borderRadius: BorderRadius.circular(8),
            ),
            child: Text('${s.needsAttention}: ${_serverErrors.join(' ')}'),
          ),
        ],
      ],
    );
  }

  Future<void> _send() async {
    setState(() {
      _sending = true;
      _serverErrors = [];
    });
    final location = _location!;
    final draft = ReportDraft(
      clientRef: newClientRef(),
      hazard: _hazard!,
      description: _description.text.trim(),
      latitude: location.latitude,
      longitude: location.longitude,
      accuracyM: location.gps.accuracyM,
      locationAdjusted: location.adjusted,
      observedAt: _observedAt,
      isSimulated: widget.services.simulateReports,
    );
    final sender = widget.services.sender;
    final result = await sender.submitNew(draft, [for (final p in _photos) p.bytes]);
    if (!mounted) return;
    switch (result) {
      case Sent():
        Navigator.of(context).pop(WizardOutcome.sent);
      case NotSent(:final entry) when entry.problem == OutboxProblem.rejected:
        // Refused by the server and the user is still here: show why and let them fix it,
        // instead of keeping a copy that would be refused again.
        await sender.discard(entry.id);
        setState(() {
          _serverErrors = entry.serverMessages;
          _sending = false;
        });
      case NotSent():
        Navigator.of(context).pop(WizardOutcome.queued);
    }
  }

  // --- Navigation ---

  bool _stepIsValid() => switch (_step) {
        0 => _hazard != null,
        1 => checkDescription(_description.text) == null,
        2 => _location != null,
        _ => true,
      };

  void _next() {
    if (!_stepIsValid()) {
      setState(() {
        _showDescriptionError = _step == 1; // shown under the text field itself
        _stepError = switch (_step) {
          0 => _s.chooseHazard,
          2 => _s.needLocation,
          _ => null,
        };
      });
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() {
      _stepError = null;
      _step++;
    });
  }

  Widget _buildButtons() {
    final s = _s;
    final last = _step == _steps - 1;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
      child: Row(children: [
        if (_step > 0)
          OutlinedButton(
            key: const Key('report.back'),
            onPressed: _sending
                ? null
                : () => setState(() {
                      _stepError = null;
                      _step--;
                    }),
            child: Text(s.back),
          ),
        const Spacer(),
        if (last)
          FilledButton.icon(
            key: const Key('report.send'),
            onPressed: _sending || _processingPhoto ? null : _send,
            icon: _sending
                ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.send),
            label: Text(_sending ? s.sending : s.send),
          )
        else
          FilledButton(
            key: const Key('report.next'),
            onPressed: _processingPhoto ? null : _next,
            child: Text(s.next),
          ),
      ]),
    );
  }

  Future<bool> _confirmLeave() async {
    final s = _s;
    final leave = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(s.leaveTitle),
        content: Text(s.leaveText),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext, false), child: Text(s.keepEditing)),
          TextButton(onPressed: () => Navigator.pop(dialogContext, true), child: Text(s.discard)),
        ],
      ),
    );
    return leave ?? false;
  }

  void _snack(String text) {
    if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }
}

class _HazardTile extends StatelessWidget {
  const _HazardTile({super.key, required this.hazard, required this.label, required this.selected, required this.onTap});
  final ReportHazard hazard;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Card(
      elevation: selected ? 2 : 0,
      color: selected ? scheme.primaryContainer : null,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: selected ? scheme.primary : scheme.outlineVariant, width: selected ? 2 : 1),
      ),
      child: ListTile(
        onTap: onTap,
        selected: selected,
        leading: Icon(ReportStrings.hazardIcon(hazard), size: 32),
        title: Text(label, style: const TextStyle(fontSize: 18)),
        trailing: selected ? const Icon(Icons.check_circle) : null,
      ),
    );
  }
}

class _PrivacyLine extends StatelessWidget {
  const _PrivacyLine({required this.text});
  final String text;

  @override
  Widget build(BuildContext context) => Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.lock_outline, size: 20, color: Theme.of(context).colorScheme.primary),
          const SizedBox(width: 8),
          Expanded(child: Text(text, key: const Key('report.privacy'))),
        ],
      );
}
