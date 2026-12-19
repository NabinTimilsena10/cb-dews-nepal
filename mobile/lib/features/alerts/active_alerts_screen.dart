import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import '../../core/language_toggle.dart';
import 'alerts_repository.dart';
import 'widgets/alert_card.dart';

/// Lists alerts in effect now. States: loading -> list / empty / error.
/// Pull down to refresh.
class ActiveAlertsScreen extends StatefulWidget {
  const ActiveAlertsScreen({
    super.key,
    required this.repository,
    required this.language,
    required this.onLanguageChanged,
    this.onOpenSettings,
  });

  final AlertsRepository repository;
  final AppLanguage language;
  final ValueChanged<AppLanguage> onLanguageChanged;

  /// Opens the language and ward settings. No settings icon if null.
  final VoidCallback? onOpenSettings;

  @override
  State<ActiveAlertsScreen> createState() => _ActiveAlertsScreenState();
}

class _ActiveAlertsScreenState extends State<ActiveAlertsScreen> {
  ActiveAlertsData? _data; // last successful result
  AppException? _error; // last error, if the last load failed
  bool _loading = true; // first load only; refreshes use the pull-down spinner

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final data = await widget.repository.fetchActiveAlerts();
      if (!mounted) return;
      setState(() {
        _data = data;
        _error = null;
        _loading = false;
      });
    } on AppException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = e;
        _loading = false;
      });
      // If old alerts are on screen, keep showing them and just mention the problem.
      if (_data != null) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(AppStrings(widget.language).errorMessage(e))),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final strings = AppStrings(widget.language);
    return Scaffold(
      appBar: AppBar(
        title: Text(strings.activeAlerts),
        actions: [
          LanguageToggle(
            language: widget.language,
            onChanged: widget.onLanguageChanged,
          ),
          if (widget.onOpenSettings != null)
            IconButton(
              icon: const Icon(Icons.settings),
              tooltip: strings.settings,
              onPressed: widget.onOpenSettings,
            ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(onRefresh: _load, child: _buildList(strings)),
    );
  }

  /// Always a scrollable list, so pull-to-refresh also works on the empty and error states.
  Widget _buildList(AppStrings strings) {
    final data = _data;
    final List<Widget> children;

    if (data == null && _error != null) {
      children = [_ErrorState(message: strings.errorMessage(_error!), strings: strings, onRetry: _retry)];
    } else if (data == null || data.alerts.isEmpty) {
      children = [_EmptyState(strings: strings)];
    } else {
      children = [
        for (final alert in data.alerts)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: AlertCard(alert: alert, language: widget.language, wards: data.wards),
          ),
      ];
    }

    return ListView(
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.all(12),
      children: [
        ...children,
        const SizedBox(height: 8),
        Text(
          strings.disclaimer,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }

  void _retry() {
    setState(() => _loading = true);
    _load();
  }
}

class _EmptyState extends StatelessWidget {
  const _EmptyState({required this.strings});

  final AppStrings strings;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 64),
      child: Column(
        children: [
          Icon(Icons.check_circle_outline, size: 64, color: Theme.of(context).colorScheme.primary),
          const SizedBox(height: 12),
          Text(strings.noActiveAlerts, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 4),
          Text(strings.pullToRefresh, style: Theme.of(context).textTheme.bodySmall),
        ],
      ),
    );
  }
}

class _ErrorState extends StatelessWidget {
  const _ErrorState({required this.message, required this.strings, required this.onRetry});

  final String message;
  final AppStrings strings;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 64, horizontal: 16),
      child: Column(
        children: [
          Icon(Icons.cloud_off, size: 64, color: Theme.of(context).colorScheme.error),
          const SizedBox(height: 12),
          Text(message, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: onRetry,
            icon: const Icon(Icons.refresh),
            label: Text(strings.retry),
          ),
        ],
      ),
    );
  }
}
