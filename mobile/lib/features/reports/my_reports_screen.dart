import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import '../../core/nepal_time.dart';
import '../../core/single_flight.dart';
import '../alerts/active_alerts_screen.dart' show RefreshSignal;
import 'outbox.dart';
import 'report_models.dart';
import 'report_strings.dart';
import 'reporting_services.dart';

/// The user's reports: first those still on the phone (outbox, "Waiting to send"), then
/// those the server has, with their review status and the authority's message.
/// Reloads when opened, when pulled down, when the app comes back to the foreground,
/// and when [refreshSignal] fires (a report push arrived, or the outbox sent one).
class MyReportsScreen extends StatefulWidget {
  const MyReportsScreen({super.key, required this.services, required this.language, this.refreshSignal});

  final ReportingServices services;
  final AppLanguage language;
  final RefreshSignal? refreshSignal;

  @override
  State<MyReportsScreen> createState() => _MyReportsScreenState();
}

class _MyReportsScreenState extends State<MyReportsScreen> {
  List<MyReport>? _reports;
  AppException? _error;
  final _singleFlight = SingleFlight<String>();
  late final AppLifecycleListener _lifecycle;

  ReportStrings get _s => ReportStrings(widget.language);

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onResume: _refresh);
    widget.refreshSignal?.addListener(_refresh);
    widget.services.sender.addListener(_onOutboxChanged);
    _refresh();
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    widget.refreshSignal?.removeListener(_refresh);
    widget.services.sender.removeListener(_onOutboxChanged);
    super.dispose();
  }

  void _onOutboxChanged() {
    if (mounted) setState(() {});
  }

  Future<void> _refresh() => _singleFlight.run('mine', () async {
        if (!widget.services.auth.isLoggedIn) return;
        try {
          final reports = await widget.services.repository.mine();
          if (mounted) {
            setState(() {
              _reports = reports;
              _error = null;
            });
          }
        } on AppException catch (e) {
          if (mounted) setState(() => _error = e);
        }
      });

  Future<void> _pullToRefresh() async {
    // Pulling down also retries the outbox, so a report waiting to send can go now.
    await Future.wait([_refresh(), widget.services.sender.retryAll()]);
  }

  @override
  Widget build(BuildContext context) {
    final s = _s;
    final outbox = widget.services.sender.entries;
    final reports = _reports;
    final children = <Widget>[
      for (final entry in outbox.reversed) _OutboxCard(entry: entry, services: widget.services, strings: s),
      if (_error != null)
        _InfoBox(
          icon: Icons.cloud_off,
          text: AppStrings(widget.language).errorMessage(_error!),
          color: Theme.of(context).colorScheme.errorContainer,
        ),
      if (!widget.services.auth.isLoggedIn) _InfoBox(icon: Icons.login, text: s.loginToSee),
      if (reports == null && _error == null && widget.services.auth.isLoggedIn)
        const Padding(padding: EdgeInsets.all(32), child: Center(child: CircularProgressIndicator())),
      if (reports != null && reports.isEmpty && outbox.isEmpty)
        Padding(padding: const EdgeInsets.all(32), child: Text(s.noReports, textAlign: TextAlign.center)),
      for (final report in reports ?? const <MyReport>[])
        _ReportCard(
          report: report,
          strings: s,
          language: widget.language,
          onTap: () => Navigator.of(context).push(MaterialPageRoute<void>(
            builder: (_) => MyReportDetailScreen(services: widget.services, language: widget.language, report: report),
          )),
        ),
    ];
    return Scaffold(
      appBar: AppBar(title: Text(s.myReports)),
      body: RefreshIndicator(
        onRefresh: _pullToRefresh,
        child: ListView(
          key: const Key('myReports.list'),
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(12),
          children: children,
        ),
      ),
    );
  }
}

/// A coloured status label with an icon (colour is never the only signal).
class ReportStatusBadge extends StatelessWidget {
  const ReportStatusBadge({super.key, required this.status, required this.strings});
  final ReportStatus status;
  final ReportStrings strings;

  @override
  Widget build(BuildContext context) {
    final (Color background, Color foreground, IconData icon) = switch (status) {
      ReportStatus.submitted => (Colors.blueGrey.shade100, Colors.blueGrey.shade900, Icons.outbox),
      ReportStatus.underReview => (Colors.amber.shade100, Colors.brown.shade900, Icons.manage_search),
      ReportStatus.verified => (Colors.green.shade100, Colors.green.shade900, Icons.verified),
      ReportStatus.rejected => (Colors.red.shade100, Colors.red.shade900, Icons.cancel_outlined),
      ReportStatus.duplicate => (Colors.purple.shade50, Colors.purple.shade900, Icons.copy_all),
      ReportStatus.unknown => (Colors.grey.shade200, Colors.grey.shade900, Icons.help_outline),
    };
    return _Chip(text: strings.status(status), icon: icon, background: background, foreground: foreground);
  }
}

class _Chip extends StatelessWidget {
  const _Chip({required this.text, required this.icon, required this.background, required this.foreground});
  final String text;
  final IconData icon;
  final Color background;
  final Color foreground;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
        decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(16)),
        child: Row(mainAxisSize: MainAxisSize.min, children: [
          Icon(icon, size: 16, color: foreground),
          const SizedBox(width: 4),
          Text(text, style: TextStyle(color: foreground, fontWeight: FontWeight.bold)),
        ]),
      );
}

class _ReportCard extends StatelessWidget {
  const _ReportCard({required this.report, required this.strings, required this.language, required this.onTap});
  final MyReport report;
  final ReportStrings strings;
  final AppLanguage language;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final s = strings;
    final ward = report.wardName(language);
    return Card(
      key: Key('myReports.report.${report.id}'),
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(children: [
                Icon(ReportStrings.hazardIcon(report.hazard)),
                const SizedBox(width: 8),
                Expanded(
                  child: Text('${s.hazard(report.hazard)} · ${s.reportNumber(report.id)}',
                      style: Theme.of(context).textTheme.titleMedium),
                ),
                ReportStatusBadge(key: Key('myReports.status.${report.id}'), status: report.status, strings: s),
              ]),
              const SizedBox(height: 6),
              Text(
                [formatNepalTime(report.createdAt, language), ward ?? s.outsidePilotShort].join(' · '),
                style: Theme.of(context).textTheme.bodySmall,
              ),
              if (report.isSimulated) Text(s.demoReport, style: TextStyle(color: Colors.purple.shade800)),
              const SizedBox(height: 4),
              Text(s.statusExplained(report.status)),
              if (report.reporterMessage.isNotEmpty) _AuthorityMessage(text: report.reporterMessage, strings: s, id: report.id),
            ],
          ),
        ),
      ),
    );
  }
}

class _AuthorityMessage extends StatelessWidget {
  const _AuthorityMessage({required this.text, required this.strings, required this.id});
  final String text;
  final ReportStrings strings;
  final int id;

  @override
  Widget build(BuildContext context) => Container(
        key: Key('myReports.message.$id'),
        width: double.infinity,
        margin: const EdgeInsets.only(top: 8),
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(
          color: Theme.of(context).colorScheme.secondaryContainer,
          borderRadius: BorderRadius.circular(8),
        ),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(strings.messageFromAuthority, style: const TextStyle(fontWeight: FontWeight.bold)),
          Text(text),
        ]),
      );
}

class _OutboxCard extends StatelessWidget {
  const _OutboxCard({required this.entry, required this.services, required this.strings});
  final OutboxEntry entry;
  final ReportingServices services;
  final ReportStrings strings;

  @override
  Widget build(BuildContext context) {
    final s = strings;
    final attention = entry.state == OutboxState.needsAttention;
    final sending = services.sender.isSending;
    return Card(
      key: Key('myReports.outbox.${entry.id}'),
      color: attention ? Theme.of(context).colorScheme.errorContainer : Colors.amber.shade50,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(children: [
              Icon(ReportStrings.hazardIcon(entry.draft.hazard)),
              const SizedBox(width: 8),
              Expanded(child: Text(s.hazard(entry.draft.hazard), style: Theme.of(context).textTheme.titleMedium)),
              _Chip(
                text: attention ? s.needsAttention : s.waitingToSend,
                icon: attention ? Icons.error_outline : Icons.schedule_send,
                background: attention ? Colors.red.shade100 : Colors.amber.shade200,
                foreground: attention ? Colors.red.shade900 : Colors.brown.shade900,
              ),
            ]),
            const SizedBox(height: 4),
            Text(entry.draft.description, maxLines: 2, overflow: TextOverflow.ellipsis),
            const SizedBox(height: 4),
            Text(s.outboxProblem(entry), key: Key('myReports.outboxProblem.${entry.id}')),
            if (entry.attempts > 0) Text(s.attempts(entry.attempts), style: Theme.of(context).textTheme.bodySmall),
            Row(mainAxisAlignment: MainAxisAlignment.end, children: [
              TextButton.icon(
                onPressed: sending ? null : () => _delete(context),
                icon: const Icon(Icons.delete_outline),
                label: Text(s.delete),
              ),
              FilledButton.tonalIcon(
                key: Key('myReports.retry.${entry.id}'),
                onPressed: sending ? null : services.sender.retryAll,
                icon: sending
                    ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.send),
                label: Text(s.retryNow),
              ),
            ]),
          ],
        ),
      ),
    );
  }

  Future<void> _delete(BuildContext context) async {
    final s = strings;
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(s.deleteTitle),
        content: Text(entry.draft.description),
        actions: [
          TextButton(onPressed: () => Navigator.pop(dialogContext, false), child: Text(s.cancel)),
          TextButton(onPressed: () => Navigator.pop(dialogContext, true), child: Text(s.delete)),
        ],
      ),
    );
    if (yes ?? false) await services.sender.discard(entry.id);
  }
}

class _InfoBox extends StatelessWidget {
  const _InfoBox({required this.icon, required this.text, this.color});
  final IconData icon;
  final String text;
  final Color? color;

  @override
  Widget build(BuildContext context) => Card(
        color: color,
        child: ListTile(leading: Icon(icon), title: Text(text)),
      );
}

/// One of the user's reports in full, with its photos (opened from the list or a push).
/// Given [report] it shows that; given only [reportId] it loads the user's reports to find it.
class MyReportDetailScreen extends StatefulWidget {
  const MyReportDetailScreen({super.key, required this.services, required this.language, this.report, this.reportId})
      : assert(report != null || reportId != null);

  final ReportingServices services;
  final AppLanguage language;
  final MyReport? report;
  final int? reportId;

  @override
  State<MyReportDetailScreen> createState() => _MyReportDetailScreenState();
}

class _MyReportDetailScreenState extends State<MyReportDetailScreen> {
  late MyReport? _report = widget.report;
  AppException? _error;

  int get _id => widget.report?.id ?? widget.reportId!;

  @override
  void initState() {
    super.initState();
    _load(); // always fresh: a push means the status has just changed
  }

  Future<void> _load() async {
    try {
      final mine = await widget.services.repository.mine();
      if (mounted) setState(() => _report = mine.where((r) => r.id == _id).firstOrNull ?? _report);
    } on AppException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = ReportStrings(widget.language);
    final report = _report;
    return Scaffold(
      appBar: AppBar(title: Text(s.reportNumber(_id))),
      body: report == null
          ? Center(
              child: _error == null
                  ? const CircularProgressIndicator()
                  : Padding(
                      padding: const EdgeInsets.all(24),
                      child: Text(AppStrings(widget.language).errorMessage(_error!), textAlign: TextAlign.center),
                    ),
            )
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  Row(children: [
                    Icon(ReportStrings.hazardIcon(report.hazard), size: 32),
                    const SizedBox(width: 8),
                    Expanded(child: Text(s.hazard(report.hazard), style: Theme.of(context).textTheme.headlineSmall)),
                    ReportStatusBadge(status: report.status, strings: s),
                  ]),
                  if (report.isSimulated) Text(s.demoReport, style: TextStyle(color: Colors.purple.shade800)),
                  const SizedBox(height: 8),
                  Text(s.statusExplained(report.status)),
                  if (report.reporterMessage.isNotEmpty)
                    _AuthorityMessage(text: report.reporterMessage, strings: s, id: report.id),
                  const Divider(height: 32),
                  _Row(label: s.description, value: report.description.isEmpty ? '–' : report.description),
                  _Row(label: s.sentAt, value: formatNepalTime(report.createdAt, widget.language)),
                  if (report.reviewedAt != null)
                    _Row(label: s.decidedAt, value: formatNepalTime(report.reviewedAt!, widget.language)),
                  _Row(
                    label: s.stepLocation,
                    value: '${report.wardName(widget.language) ?? s.outsidePilotShort}\n'
                        '${report.latitude.toStringAsFixed(5)}, ${report.longitude.toStringAsFixed(5)}',
                  ),
                  if (report.photos.isNotEmpty) ...[
                    const SizedBox(height: 8),
                    Text(s.photos, style: Theme.of(context).textTheme.titleSmall),
                    const SizedBox(height: 8),
                    Wrap(spacing: 8, runSpacing: 8, children: [
                      for (final photo in report.photos) _Thumbnail(services: widget.services, path: photo.thumbnailUrl),
                    ]),
                  ],
                ],
              ),
            ),
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({required this.label, required this.value});
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(label, style: Theme.of(context).textTheme.labelMedium),
          Text(value),
        ]),
      );
}

/// A private photo thumbnail: loaded with the user's login, never from a public address.
class _Thumbnail extends StatelessWidget {
  const _Thumbnail({required this.services, required this.path});
  final ReportingServices services;
  final String path;

  @override
  Widget build(BuildContext context) => SizedBox.square(
        dimension: 96,
        child: FutureBuilder<Uint8List>(
          future: services.repository.photo(path),
          builder: (context, snapshot) => ClipRRect(
            borderRadius: BorderRadius.circular(8),
            child: snapshot.hasData
                ? Image.memory(snapshot.data!, fit: BoxFit.cover)
                : ColoredBox(
                    color: Colors.grey.shade200,
                    child: Icon(snapshot.hasError ? Icons.broken_image_outlined : Icons.image_outlined),
                  ),
          ),
        ),
      );
}
