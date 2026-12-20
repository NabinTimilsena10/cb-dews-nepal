import 'package:material_ui/material_ui.dart';

import 'core/language.dart';
import 'features/alerts/active_alerts_screen.dart';
import 'features/alerts/alert_detail_screen.dart';
import 'features/alerts/alerts_repository.dart';
import 'features/auth/auth_screen.dart';
import 'features/auth/auth_strings.dart';
import 'features/push/device_registration.dart';
import 'features/push/push_service.dart';
import 'features/reports/my_reports_screen.dart';
import 'features/reports/report_strings.dart';
import 'features/reports/report_wizard_screen.dart';
import 'features/reports/reporting_services.dart';
import 'features/settings/settings_store.dart';
import 'features/settings/setup_screen.dart';
import 'theme/app_theme.dart';

/// The app root. First launch: the setup screen. After that: Active Alerts, with a
/// settings icon, the account menu and "Report a hazard". Tapping a notification opens
/// that alert, or that report.
///
/// Alerts never need a login. Reporting does: "Report a hazard" asks the user to log in
/// or register first.
class CbDewsApp extends StatefulWidget {
  const CbDewsApp({super.key, required this.alertsRepository, required this.settingsStore, this.push, this.reporting});

  final AlertsRepository alertsRepository;
  final SettingsStore settingsStore;

  /// Null when Firebase is not available (the app still shows alerts, without push).
  final PushService? push;

  /// Accounts and hazard reports. Null hides them (e.g. in tests of the alert screens).
  final ReportingServices? reporting;

  @override
  State<CbDewsApp> createState() => _CbDewsAppState();
}

class _CbDewsAppState extends State<CbDewsApp> {
  // Lets the push code open a screen without a BuildContext.
  final _navigator = GlobalKey<NavigatorState>();
  final _messenger = GlobalKey<ScaffoldMessengerState>();
  late UserSettings? _settings = widget.settingsStore.load();

  /// Tells the Active Alerts list to reload (push arrived, notification tapped).
  final _refreshAlerts = RefreshSignal();

  /// Tells My reports to reload (a report update arrived, the outbox sent a report).
  final _refreshReports = RefreshSignal();

  @override
  void initState() {
    super.initState();
    final reporting = widget.reporting;
    if (reporting != null) {
      reporting.auth.addListener(_onAuthChanged);
      reporting.sender.addListener(_onOutboxChanged);
      reporting.sender.onSent = (_) => _refreshReports.request();
      WidgetsBinding.instance.addPostFrameCallback((_) => _tellIfLoginWasLost());
    }

    final push = widget.push;
    if (push == null) return;
    push.onOpenAlert = (alertId) {
      _openAlert(alertId);
      _refreshAlerts.request(); // the list behind the detail screen is up to date too
    };
    push.onOpenReport = _openReport;
    push.onAlertReceived = _refreshAlerts.request;
    push.onReportUpdate = _refreshReports.request;
    final settings = _settings;
    if (settings != null) push.start(settings);
    // Started by tapping a notification? Open it once the first screen is up.
    // (No refresh needed: the list was just created and is loading already.)
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      switch (await push.launchTarget()) {
        case AlertTarget(:final id):
          _openAlert(id);
        case ReportTarget(:final id):
          _openReport(id);
        case null:
          break;
      }
    });
  }

  @override
  void dispose() {
    widget.reporting?.auth.removeListener(_onAuthChanged);
    widget.reporting?.sender.removeListener(_onOutboxChanged);
    _refreshAlerts.dispose();
    _refreshReports.dispose();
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
      scaffoldMessengerKey: _messenger,
      home: settings == null
          ? SetupScreen(repository: widget.alertsRepository, onSaved: _finishFirstSetup)
          : ActiveAlertsScreen(
              repository: widget.alertsRepository,
              language: settings.language,
              wardIds: settings.wardIds,
              refreshSignal: _refreshAlerts,
              onLanguageChanged: (l) => _save(settings.copyWith(language: l)),
              onOpenSettings: _openSettings,
              floatingActionButton: widget.reporting == null
                  ? null
                  : FloatingActionButton.extended(
                      key: const Key('home.reportHazard'),
                      onPressed: _startReport,
                      icon: const Icon(Icons.campaign),
                      label: Text(ReportStrings(settings.language).reportHazard),
                    ),
              extraActions: [if (widget.reporting != null) _accountMenu(settings.language)],
            ),
    );
  }

  // --- Account menu ---

  Widget _accountMenu(AppLanguage language) {
    final reporting = widget.reporting!;
    final auth = AuthStrings(language);
    final reports = ReportStrings(language);
    final user = reporting.auth.user;
    final waiting = reporting.sender.entries.length;
    return PopupMenuButton<String>(
      key: const Key('home.account'),
      tooltip: auth.account,
      icon: Badge(
        isLabelVisible: waiting > 0, // reports waiting to be sent
        label: Text(AppStrings(language).digits(waiting)),
        child: Icon(user == null ? Icons.account_circle_outlined : Icons.account_circle),
      ),
      onSelected: (choice) => switch (choice) {
        'reports' => _openMyReports(),
        'login' => _logIn(),
        'logout' => _logOut(),
        _ => null,
      },
      itemBuilder: (_) => [
        if (user != null) PopupMenuItem(enabled: false, child: Text(auth.loggedInAs(user.fullName))),
        PopupMenuItem(
          key: const Key('menu.myReports'),
          value: 'reports',
          child: ListTile(leading: const Icon(Icons.list_alt), title: Text(reports.myReports)),
        ),
        if (user == null)
          PopupMenuItem(
            key: const Key('menu.login'),
            value: 'login',
            child: ListTile(leading: const Icon(Icons.login), title: Text(auth.logIn)),
          )
        else
          PopupMenuItem(
            key: const Key('menu.logout'),
            value: 'logout',
            child: ListTile(leading: const Icon(Icons.logout), title: Text(auth.logOut)),
          ),
      ],
    );
  }

  void _onAuthChanged() {
    if (!mounted) return;
    setState(() {}); // the account menu shows the new state
    widget.push?.resync(); // link (or no longer link) this phone to the account
    if (widget.reporting!.auth.isLoggedIn) widget.reporting!.sender.sendWaiting(); // reports waiting for a login
  }

  void _onOutboxChanged() {
    if (mounted) setState(() {});
  }

  void _tellIfLoginWasLost() {
    final auth = widget.reporting!.auth;
    if (!auth.sessionLost) return;
    auth.lostSessionShown();
    _messenger.currentState?.showSnackBar(SnackBar(
      duration: const Duration(seconds: 8),
      content: Text(AuthStrings(_language).sessionLost),
      action: SnackBarAction(label: AuthStrings(_language).logIn, onPressed: _logIn),
    ));
  }

  Future<bool> _logIn({bool explainWhy = false}) async {
    final ok = await _navigator.currentState?.push<bool>(MaterialPageRoute(
      builder: (_) => AuthScreen(session: widget.reporting!.auth, language: _language, explainWhy: explainWhy),
    ));
    return ok ?? false;
  }

  Future<void> _logOut() async {
    final reporting = widget.reporting!;
    final waiting = reporting.sender.entries.length; // this account's reports only
    final strings = AuthStrings(_language);
    final context = _navigator.currentContext;
    if (waiting > 0 && context != null) {
      // Waiting reports stay tied to this account: keep them for its next login, or delete them.
      final reports = ReportStrings(_language);
      final choice = await showDialog<_WaitingChoice>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: Text(strings.logOut),
          content: Text(reports.logoutWithWaiting(waiting)),
          actions: [
            TextButton(onPressed: () => Navigator.pop(dialogContext), child: Text(reports.cancel)),
            TextButton(
              key: const Key('logout.delete'),
              onPressed: () => Navigator.pop(dialogContext, _WaitingChoice.delete),
              child: Text(reports.deleteThem),
            ),
            FilledButton(
              key: const Key('logout.keep'),
              onPressed: () => Navigator.pop(dialogContext, _WaitingChoice.keep),
              child: Text(reports.keepForLater),
            ),
          ],
        ),
      );
      if (choice == null) return; // cancelled: stay logged in
      if (choice == _WaitingChoice.delete) await reporting.sender.discardMine();
    }
    await reporting.auth.logout(beforeLogout: widget.push?.unlinkAccount);
    _messenger.currentState?.showSnackBar(SnackBar(content: Text(strings.loggedOut)));
  }

  // --- Reporting ---

  Future<void> _startReport() async {
    final reporting = widget.reporting!;
    if (!reporting.auth.isLoggedIn && !await _logIn(explainWhy: true)) return;
    // A message still on screen (e.g. "Welcome") would cover the wizard's Next button.
    _messenger.currentState?.hideCurrentSnackBar();
    final outcome = await _navigator.currentState?.push<WizardOutcome>(MaterialPageRoute(
      builder: (_) => ReportWizardScreen(services: reporting, language: _language),
    ));
    if (outcome == null) return;
    final strings = ReportStrings(_language);
    _messenger.currentState?.showSnackBar(SnackBar(
      duration: const Duration(seconds: 6),
      content: Text(outcome == WizardOutcome.sent ? strings.sentOk : strings.savedOffline),
    ));
    _openMyReports();
  }

  void _openMyReports() {
    _navigator.currentState?.push(MaterialPageRoute<void>(
      builder: (_) => MyReportsScreen(services: widget.reporting!, language: _language, refreshSignal: _refreshReports),
    ));
  }

  Future<void> _openReport(int reportId) async {
    final reporting = widget.reporting;
    if (reporting == null) return;
    _refreshReports.request();
    if (!reporting.auth.isLoggedIn && !await _logIn()) return;
    _navigator.currentState?.push(MaterialPageRoute<void>(
      builder: (_) => MyReportDetailScreen(services: reporting, language: _language, reportId: reportId),
    ));
  }

  // --- Settings and alerts (unchanged) ---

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
      _messenger.currentState?.showSnackBar(SnackBar(content: Text(strings.permissionDenied)));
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

/// What to do with the account's waiting reports when it logs out.
enum _WaitingChoice { keep, delete }
