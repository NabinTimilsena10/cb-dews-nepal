import 'package:flutter/foundation.dart' show listEquals;
import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import '../../core/language_toggle.dart';
import '../../core/single_flight.dart';
import '../risk/current_risk.dart';
import '../risk/risk_card.dart';
import 'alerts_repository.dart';
import 'widgets/alert_card.dart';

/// Lets code outside the screen (push messages, notification taps) ask the list to reload.
class RefreshSignal extends ChangeNotifier {
  void request() => notifyListeners();
}

/// Lists alerts in effect now, for the user's wards or for all wards, under the card with
/// the current risk level in the user's wards ([risk]).
/// States: loading -> list / empty / error.
///
/// The list (and the risk card) reloads when: pulled down, the app comes back to the foreground,
/// [refreshSignal] fires, or the wards/filter change. Triggers that happen at the
/// same time share one request (see SingleFlight).
class ActiveAlertsScreen extends StatefulWidget {
  const ActiveAlertsScreen({
    super.key,
    required this.repository,
    required this.language,
    required this.wardIds,
    required this.onLanguageChanged,
    this.onOpenSettings,
    this.refreshSignal,
    this.floatingActionButton,
    this.extraActions = const [],
    this.leading,
    this.risk,
  });

  final AlertsRepository repository;
  final AppLanguage language;

  /// The wards chosen in setup, used by "My wards".
  final List<int> wardIds;
  final ValueChanged<AppLanguage> onLanguageChanged;

  /// Opens the language and ward settings. No settings icon if null.
  final VoidCallback? onOpenSettings;

  /// Fired from outside to reload the list, e.g. when a push arrives.
  final RefreshSignal? refreshSignal;

  /// E.g. "Report a hazard". The list leaves room for it at the bottom.
  final Widget? floatingActionButton;

  /// Extra app bar buttons, e.g. the account menu.
  final List<Widget> extraActions;

  /// Shown at the left of the app bar, e.g. the SOS button.
  final Widget? leading;

  /// The current risk levels, shown in a card at the top. No card if null.
  final CurrentRisk? risk;

  @override
  State<ActiveAlertsScreen> createState() => _ActiveAlertsScreenState();
}

class _ActiveAlertsScreenState extends State<ActiveAlertsScreen> {
  ActiveAlertsData? _data; // last successful result
  AppException? _error; // last error, if the last load failed
  bool _loading = true; // first load (or filter change) only; refreshes keep the list on screen
  bool _showAll = false; // default: only the user's own wards

  final _singleFlight = SingleFlight<String>();
  late final AppLifecycleListener _lifecycle;

  /// Identifies which list is shown, e.g. "all" or "wards:1,2".
  String get _scope => _showAll ? 'all' : 'wards:${widget.wardIds.join(',')}';

  @override
  void initState() {
    super.initState();
    _lifecycle = AppLifecycleListener(onResume: _refresh);
    widget.refreshSignal?.addListener(_refresh);
    _refresh();
  }

  @override
  void didUpdateWidget(ActiveAlertsScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.refreshSignal != widget.refreshSignal) {
      oldWidget.refreshSignal?.removeListener(_refresh);
      widget.refreshSignal?.addListener(_refresh);
    }
    // Wards changed in settings: the "My wards" list is now a different list.
    // (No setState here: the screen is rebuilt right after didUpdateWidget anyway.)
    if (!_showAll && !listEquals(oldWidget.wardIds, widget.wardIds)) _startOver();
  }

  @override
  void dispose() {
    _lifecycle.dispose();
    widget.refreshSignal?.removeListener(_refresh);
    super.dispose();
  }

  /// Reload the list and the risk card. If a reload is already running, wait for that one.
  Future<void> _refresh() {
    final scope = _scope;
    return Future.wait([
      _singleFlight.run(scope, () => _load(scope)),
      if (widget.risk != null) widget.risk!.refresh(), // a failure is shown in the card itself
    ]);
  }

  /// Switch to a different list: show the spinner (not the old list) and load it.
  void _startOver() {
    _data = null;
    _error = null;
    _loading = true;
    _refresh();
  }

  void _setShowAll(bool showAll) {
    if (showAll == _showAll) return;
    setState(() {
      _showAll = showAll;
      _startOver();
    });
  }

  Future<void> _load(String scope) async {
    final wardIds = _showAll ? null : widget.wardIds;
    try {
      final data = await widget.repository.fetchActiveAlerts(wardIds: wardIds);
      // The user switched lists while this was loading: this result is for the old list.
      if (!mounted || scope != _scope) return;
      setState(() {
        _data = data;
        _error = null;
        _loading = false;
      });
    } on AppException catch (e) {
      if (!mounted || scope != _scope) return;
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
        leading: widget.leading,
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
          ...widget.extraActions,
        ],
      ),
      floatingActionButton: widget.floatingActionButton,
      body: RefreshIndicator(onRefresh: _refresh, child: _buildList(strings)),
    );
  }

  /// Always a scrollable list, so pull-to-refresh also works on the empty and error states.
  /// From the top: the risk card, the My wards / All wards switch, the alerts.
  Widget _buildList(AppStrings strings) {
    final data = _data;
    final List<Widget> children;

    if (_loading) {
      children = [const Padding(padding: EdgeInsets.symmetric(vertical: 48), child: Center(child: CircularProgressIndicator()))];
    } else if (data == null && _error != null) {
      children = [_ErrorState(message: strings.errorMessage(_error!), strings: strings, onRetry: _retry)];
    } else if (data == null || data.alerts.isEmpty) {
      children = [
        _EmptyState(
          message: _showAll ? strings.noActiveAlerts : strings.noActiveAlertsForMyWards,
          strings: strings,
        ),
      ];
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
        if (widget.risk != null) RiskCard(risk: widget.risk!, language: widget.language, wardIds: widget.wardIds),
        SegmentedButton<bool>(
          segments: [
            ButtonSegment(value: false, label: Text(strings.myWards), icon: const Icon(Icons.home_outlined)),
            ButtonSegment(value: true, label: Text(strings.allWards), icon: const Icon(Icons.map_outlined)),
          ],
          selected: {_showAll},
          onSelectionChanged: (selection) => _setShowAll(selection.first),
        ),
        const SizedBox(height: 12),
        ...children,
        const SizedBox(height: 8),
        Text(
          strings.disclaimer,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodySmall,
        ),
        if (widget.floatingActionButton != null) const SizedBox(height: 80), // not hidden under the button
      ],
    );
  }

  void _retry() {
    setState(() => _loading = true);
    _refresh();
  }
}

class _EmptyState extends StatelessWidget {
  const _EmptyState({required this.message, required this.strings});

  final String message;
  final AppStrings strings;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 64),
      child: Column(
        children: [
          Icon(Icons.check_circle_outline, size: 64, color: Theme.of(context).colorScheme.primary),
          const SizedBox(height: 12),
          Text(message, textAlign: TextAlign.center, style: Theme.of(context).textTheme.titleMedium),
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
