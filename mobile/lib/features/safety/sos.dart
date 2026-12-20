import 'package:material_ui/material_ui.dart';

import '../../core/language.dart';
import '../../core/phone_actions.dart';
import '../offline/offline_bundle.dart';
import '../offline/offline_content.dart';
import '../reports/device_inputs.dart';
import '../reports/report_strings.dart';
import 'contacts_screen.dart';
import 'safety_strings.dart';

/// The categories the SOS sheet offers, in this order: police (100), ambulance (102) and
/// the disaster hotline (1234). The numbers themselves come from the contacts data.
const sosCategories = [ContactCategory.police, ContactCategory.ambulance, ContactCategory.disaster];

/// The red SOS button at the top left of every main screen.
class SosButton extends StatelessWidget {
  const SosButton({super.key, required this.content, required this.language, required this.phone, required this.location});

  final OfflineContent content;
  final AppLanguage language;
  final PhoneActions phone;
  final LocationProvider location;

  @override
  Widget build(BuildContext context) => IconButton.filled(
        key: const Key('sos.button'),
        tooltip: SafetyStrings(language).sosTooltip,
        style: IconButton.styleFrom(backgroundColor: Colors.red.shade700, foregroundColor: Colors.white),
        icon: const Icon(Icons.sos, size: 28),
        onPressed: () => showModalBottomSheet<void>(
          context: context,
          isScrollControlled: true,
          showDragHandle: true,
          builder: (_) => SosSheet(content: content, language: language, phone: phone, location: location),
        ),
      );
}

/// Personal safety only (decision D6): big buttons that open the dialer for 100, 102 and
/// 1234, and "Share my location by SMS", which opens the phone's SMS app with the location
/// written in; the user chooses the recipient there. Nothing is sent to our server.
class SosSheet extends StatefulWidget {
  const SosSheet({super.key, required this.content, required this.language, required this.phone, required this.location});

  final OfflineContent content;
  final AppLanguage language;
  final PhoneActions phone;
  final LocationProvider location;

  @override
  State<SosSheet> createState() => _SosSheetState();
}

class _SosSheetState extends State<SosSheet> {
  bool _locating = false;
  LocationProblem? _problem;
  bool _smsFailed = false;

  Future<void> _shareLocation() async {
    setState(() {
      _locating = true;
      _problem = null;
      _smsFailed = false;
    });
    try {
      final fix = await widget.location.currentFix();
      final body = SafetyStrings(widget.language).smsBody(
        latitude: fix.latitude,
        longitude: fix.longitude,
        accuracyM: fix.accuracyM,
        at: DateTime.now(),
      );
      final opened = await widget.phone.composeSms(body);
      if (mounted) setState(() => _smsFailed = !opened);
    } on LocationFailure catch (e) {
      if (mounted) setState(() => _problem = e.problem);
    } finally {
      if (mounted) setState(() => _locating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = SafetyStrings(widget.language);
    final numbers = [for (final c in sosCategories) ?widget.content.national(c)];
    final problem = _problem;
    final text = Theme.of(context).textTheme;
    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 16),
        child: Column(
          key: const Key('sos.sheet'),
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(s.sosTitle, style: text.headlineSmall?.copyWith(fontWeight: FontWeight.bold)),
            const SizedBox(height: 4),
            Text(s.sosIntro),
            const SizedBox(height: 12),
            if (numbers.isEmpty) Text(s.noSosNumbers, style: text.titleMedium),
            for (final c in numbers)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: CallButton(
                  phoneNumber: c.phone,
                  label: '${s.call(c.phone)} · ${c.name(widget.language)}',
                  phone: widget.phone,
                  language: widget.language,
                  height: 64,
                ),
              ),
            const Divider(height: 24),
            OutlinedButton.icon(
              key: const Key('sos.shareLocation'),
              style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(56), textStyle: text.titleMedium),
              onPressed: _locating ? null : _shareLocation,
              icon: _locating
                  ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                  : const Icon(Icons.share_location),
              label: Text(_locating ? s.findingLocation : s.shareLocation),
            ),
            const SizedBox(height: 4),
            Text(s.shareLocationHelp, style: text.bodySmall),
            if (problem != null) ...[
              const SizedBox(height: 8),
              Text(ReportStrings(widget.language).locationProblem(problem), style: TextStyle(color: Colors.red.shade800)),
              if (problem != LocationProblem.timeout)
                Align(
                  alignment: Alignment.centerLeft,
                  child: TextButton(
                    onPressed: () => widget.location.openSettings(problem),
                    child: Text(ReportStrings(widget.language).openSettings),
                  ),
                ),
            ],
            if (_smsFailed) ...[
              const SizedBox(height: 8),
              Text(s.smsFailed, style: TextStyle(color: Colors.red.shade800)),
            ],
            const SizedBox(height: 12),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(Icons.lock_outline, size: 18),
                const SizedBox(width: 6),
                Expanded(child: Text(s.sosPrivacy, style: text.bodySmall)),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
