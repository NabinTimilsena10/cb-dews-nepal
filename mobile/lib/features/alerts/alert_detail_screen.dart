import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import 'alerts_repository.dart';
import 'models/alert.dart';
import 'models/ward.dart';
import 'widgets/alert_card.dart';

/// One alert, opened by tapping its notification. Loads `GET /api/alerts/<id>/`.
class AlertDetailScreen extends StatefulWidget {
  const AlertDetailScreen({super.key, required this.alertId, required this.repository, required this.language});

  final int alertId;
  final AlertsRepository repository;
  final AppLanguage language;

  @override
  State<AlertDetailScreen> createState() => _AlertDetailScreenState();
}

class _AlertDetailScreenState extends State<AlertDetailScreen> {
  Alert? _alert;
  Map<int, Ward> _wards = const {};
  AppException? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _error = null);
    try {
      final wards = widget.repository.fetchWardNames(); // at the same time as the alert
      final alert = await widget.repository.fetchAlert(widget.alertId);
      final names = await wards;
      if (!mounted) return;
      setState(() {
        _alert = alert;
        _wards = names;
      });
    } on AppException catch (e) {
      if (mounted) setState(() => _error = e);
    }
  }

  @override
  Widget build(BuildContext context) {
    final strings = AppStrings(widget.language);
    return Scaffold(
      appBar: AppBar(title: Text(strings.alertDetail)),
      body: _body(strings),
    );
  }

  Widget _body(AppStrings strings) {
    final alert = _alert;
    final error = _error;
    if (error != null) {
      // 404: the alert was cancelled (or never published), so it is no longer public.
      final notFound = error is ServerException && error.statusCode == 404;
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(notFound ? strings.alertNotAvailable : strings.errorMessage(error), textAlign: TextAlign.center),
              if (!notFound) ...[
                const SizedBox(height: 16),
                FilledButton.icon(onPressed: _load, icon: const Icon(Icons.refresh), label: Text(strings.retry)),
              ],
            ],
          ),
        ),
      );
    }
    if (alert == null) return const Center(child: CircularProgressIndicator());
    final expired = alert.expiresAt.isBefore(DateTime.now());
    return ListView(
      padding: const EdgeInsets.all(12),
      children: [
        if (expired)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Text(strings.alertExpired, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ),
        AlertCard(alert: alert, language: widget.language, wards: _wards),
        const SizedBox(height: 8),
        Text(strings.disclaimer, textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodySmall),
      ],
    );
  }
}
