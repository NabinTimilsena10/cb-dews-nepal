import 'package:material_ui/material_ui.dart';

import 'core/language.dart';
import 'features/alerts/active_alerts_screen.dart';
import 'features/alerts/alert_detail_screen.dart';
import 'features/alerts/alerts_repository.dart';
import 'features/push/push_service.dart';
import 'features/settings/settings_store.dart';
import 'features/settings/setup_screen.dart';
import 'theme/app_theme.dart';

/// The app root. First launch: the setup screen. After that: Active Alerts, with a
/// settings icon. Tapping an alert notification opens that alert's detail screen.
class CbDewsApp extends StatefulWidget {
  const CbDewsApp({super.key, required this.alertsRepository, required this.settingsStore, this.push});

  final AlertsRepository alertsRepository;
  final SettingsStore settingsStore;

  /// Null when Firebase is not available (the app still shows alerts, without push).
  final PushService? push;

  @override
  State<CbDewsApp> createState() => _CbDewsAppState();
}

class _CbDewsAppState extends State<CbDewsApp> {
  // Lets the push code open a screen without a BuildContext.
  final _navigator = GlobalKey<NavigatorState>();
  late UserSettings? _settings = widget.settingsStore.load();

  /// Tells the Active Alerts list to reload (push arrived, notification tapped).
  final _refreshAlerts = RefreshSignal();

  @override
  void initState() {
    super.initState();
    final push = widget.push;
    if (push == null) return;
    push.onOpenAlert = (alertId) {
      _openAlert(alertId);
      _refreshAlerts.request(); // the list behind the detail screen is up to date too
    };
    push.onAlertReceived = _refreshAlerts.request;
    final settings = _settings;
    if (settings != null) push.start(settings);
    // Started by tapping a notification? Open that alert once the first screen is up.
    // (No refresh needed: the list was just created and is loading already.)
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      final alertId = await push.launchAlertId();
      if (alertId != null) _openAlert(alertId);
    });
  }

  @override
  void dispose() {
    _refreshAlerts.dispose();
    super.dispose();
  }

  AppLanguage get _language => _settings?.language ?? AppLanguage.ne;

  @override
  Widget build(BuildContext context) {
    final settings = _settings;
    return MaterialApp(
      title: 'CB-DEWS Nepal',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      navigatorKey: _navigator,
      home: settings == null
          ? SetupScreen(repository: widget.alertsRepository, onSaved: _finishFirstSetup)
          : ActiveAlertsScreen(
              repository: widget.alertsRepository,
              language: settings.language,
              wardIds: settings.wardIds,
              refreshSignal: _refreshAlerts,
              onLanguageChanged: (l) => _save(settings.copyWith(language: l)),
              onOpenSettings: _openSettings,
            ),
    );
  }

  /// Save, show the new settings, and re-register for push if anything changed.
  Future<void> _save(UserSettings settings) async {
    await widget.settingsStore.save(settings);
    setState(() => _settings = settings);
    await widget.push?.start(settings);
  }

  Future<void> _finishFirstSetup(UserSettings settings) async {
    await _save(settings);
    await _askForNotifications();
  }

  /// Explain in one sentence why, then let Android ask (Android 13+). Asked only once.
  Future<void> _askForNotifications() async {
    final push = widget.push;
    final context = _navigator.currentContext;
    if (push == null || context == null || widget.settingsStore.permissionExplained) return;
    final strings = AppStrings(_language);
    await showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (dialogContext) => AlertDialog(
        title: Text(strings.permissionTitle),
        content: Text(strings.permissionReason),
        actions: [
          FilledButton(onPressed: () => Navigator.pop(dialogContext), child: Text(strings.continueLabel)),
        ],
      ),
    );
    await widget.settingsStore.setPermissionExplained();
    final allowed = await push.requestPermission();
    if (!allowed && mounted) {
      final messengerContext = _navigator.currentContext;
      if (messengerContext != null && messengerContext.mounted) {
        ScaffoldMessenger.of(messengerContext).showSnackBar(SnackBar(content: Text(strings.permissionDenied)));
      }
    }
  }

  void _openSettings() {
    _navigator.currentState?.push(MaterialPageRoute<void>(
      builder: (_) => SetupScreen(
        repository: widget.alertsRepository,
        initial: _settings,
        onSaved: (settings) {
          _navigator.currentState?.pop();
          _save(settings);
        },
      ),
    ));
  }

  void _openAlert(int alertId) {
    _navigator.currentState?.push(MaterialPageRoute<void>(
      builder: (_) => AlertDetailScreen(
        alertId: alertId,
        repository: widget.alertsRepository,
        language: _language,
      ),
    ));
  }
}
