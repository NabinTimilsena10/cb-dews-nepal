import 'package:material_ui/material_ui.dart';

import 'core/errors.dart';
import 'core/language.dart';
import 'core/language_toggle.dart';
import 'core/phone_actions.dart';
import 'features/alerts/active_alerts_screen.dart';
import 'features/alerts/alert_detail_screen.dart';
import 'features/alerts/alerts_repository.dart';
import 'features/auth/auth_screen.dart';
import 'features/auth/auth_strings.dart';
import 'features/offline/offline_bundle.dart';
import 'features/offline/offline_content.dart';
import 'features/push/device_registration.dart';
import 'features/push/push_service.dart';
import 'features/reports/device_inputs.dart';
import 'features/reports/my_reports_screen.dart';
import 'features/reports/report_strings.dart';
import 'features/reports/report_wizard_screen.dart';
import 'features/reports/reporting_services.dart';
import 'features/risk/current_risk.dart';
import 'features/safety/centres_screen.dart';
import 'features/safety/contacts_screen.dart';
import 'features/safety/guidelines_screen.dart';
import 'features/safety/safety_strings.dart';
import 'features/safety/sos.dart';
import 'features/settings/server_settings.dart';
import 'features/settings/settings_store.dart';
import 'features/settings/setup_screen.dart';
import 'home_shell.dart';
import 'theme/app_theme.dart';

/// The app root. First launch: the setup screen. After that, four tabs: Active Alerts
/// (with the settings icon, the account menu and "Report a hazard"), Safety guidelines,
/// Emergency contacts and Evacuation centres. Every tab has the SOS button at the top left.
/// Tapping a notification opens that alert, or that report.
///
/// Alerts, safety content and SOS never need a login. Reporting does: "Report a hazard"
/// asks the user to log in or register first.
class CbDewsApp extends StatefulWidget {
  const CbDewsApp({
    super.key,
    required this.alertsRepository,
    required this.settingsStore,
    this.push,
    this.reporting,
    this.content,
    this.phone,
    this.location,
    this.server,
    this.risk,
    this.showMaps = true,
  });

  final AlertsRepository alertsRepository;
  final SettingsStore settingsStore;

  /// Null when Firebase is not available (the app still shows alerts, without push).
  final PushService? push;

  /// Accounts and hazard reports. Null hides them (e.g. in tests of the alert screens).
  final ReportingServices? reporting;

  /// Safety guidelines, emergency contacts and evacuation centres, saved for offline use.
  /// Null: only the Active Alerts screen, no tabs and no SOS (e.g. in tests of the alerts).
  final OfflineContent? content;

  /// Opens the dialer and the SMS app. Default: the real phone apps.
  final PhoneActions? phone;

  /// GPS for SOS "share my location" and sorting centres. Default: the reporting GPS.
  final LocationProvider? location;

  /// The server address setting (Settings > Advanced). Null hides it (e.g. in tests).
  final ServerSettings? server;

  /// The current risk levels for the card at the top of the Alerts tab. Null: no card.
  final CurrentRisk? risk;

  /// False in widget tests (maps load tiles from the internet).
  final bool showMaps;

  @override
  State<CbDewsApp> createState() => _CbDewsAppState();
}

class _CbDewsAppState extends State<CbDewsApp> {
  // Lets the push code open a screen without a BuildContext.
  final _navigator = GlobalKey<NavigatorState>();
  final _messenger = GlobalKey<ScaffoldMessengerState>();
  late UserSettings? _settings = widget.settingsStore.load();

  /// True when none of the saved wards is offered any more: the setup screen asks again.
  bool _chooseWardsAgain = false;
  // Read from the widget each time, so a new CbDewsApp passed in (runApp again) is used.
  final _realPhone = UrlLauncherPhoneActions();
  final _realLocation = GeolocatorLocationProvider();
  PhoneActions get _phone => widget.phone ?? _realPhone;
  LocationProvider get _location => widget.location ?? widget.reporting?.location ?? _realLocation;

  /// Tells the Active Alerts list to reload (push arrived, notification tapped).
  final _refreshAlerts = RefreshSignal();

  /// Tells My reports to reload (a report update arrived, the outbox sent a report).
  final _refreshReports = RefreshSignal();

  @override
  void initState() {
    super.initState();
    if (_settings != null) WidgetsBinding.instance.addPostFrameCallback((_) => _checkSavedWards());
    final reporting = widget.reporting;
    if (reporting != null) {
      reporting.auth.addListener(_onAuthChanged);
      reporting.sender.addListener(_onOutboxChanged);
      reporting.sender.onSent = (_) => _refreshReports.request();
      WidgetsBinding.instance.addPostFrameCallback((_) => _tellIfLoginWasLost());
    }

    final server = widget.server;
    if (server != null) {
      server.beforeChange = _beforeServerChange;
      server.addListener(_onServerChanged);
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
    widget.server?.removeListener(_onServerChanged);
    widget.server?.beforeChange = null;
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
          ? SetupScreen(repository: widget.alertsRepository, onSaved: _finishFirstSetup, server: widget.server)
          : _chooseWardsAgain
              ? SetupScreen(
                  repository: widget.alertsRepository,
                  initial: settings.copyWith(wardIds: []),
                  notice: AppStrings(settings.language).wardsChanged,
                  server: widget.server,
                  onSaved: (chosen) async {
                    await _save(chosen);
                    if (mounted) setState(() => _chooseWardsAgain = false);
                  },
                )
              : widget.content == null
                  ? _alertsScreen(settings)
                  : _tabs(settings, widget.content!),
    );
  }

  Widget _alertsScreen(UserSettings settings, {Widget? leading}) => ActiveAlertsScreen(
        repository: widget.alertsRepository,
        language: settings.language,
        wardIds: settings.wardIds,
        refreshSignal: _refreshAlerts,
        onLanguageChanged: (l) => _save(settings.copyWith(language: l)),
        onOpenSettings: _openSettings,
        leading: leading,
        risk: widget.risk,
        floatingActionButton: widget.reporting == null
            ? null
            : FloatingActionButton.extended(
                key: const Key('home.reportHazard'),
                onPressed: _startReport,
                icon: const Icon(Icons.campaign),
                label: Text(ReportStrings(settings.language).reportHazard),
              ),
        extraActions: [if (widget.reporting != null) _accountMenu(settings.language)],
      );

  // --- Tabs: Alerts, Safety, Contacts, Centres ---

  Widget _tabs(UserSettings settings, OfflineContent content) {
    final language = settings.language;
    final s = SafetyStrings(language);
    final sos = SosButton(content: content, language: language, phone: _phone, location: _location);
    final actions = [
      LanguageToggle(language: language, onChanged: (l) => _save(settings.copyWith(language: l))),
    ];
    return HomeShell(tabs: [
      HomeTab(
        key: 'alerts',
        icon: Icons.notifications_outlined,
        selectedIcon: Icons.notifications,
        label: s.tabAlerts,
        build: (_) => _alertsScreen(settings, leading: sos),
      ),
      HomeTab(
        key: 'safety',
        icon: Icons.health_and_safety_outlined,
        selectedIcon: Icons.health_and_safety,
        label: s.tabSafety,
        build: (_) => GuidelinesScreen(content: content, language: language, leading: sos, actions: actions),
      ),
      HomeTab(
        key: 'contacts',
        icon: Icons.call_outlined,
        selectedIcon: Icons.call,
        label: s.tabContacts,
        build: (_) => ContactsScreen(
          content: content,
          language: language,
          phone: _phone,
          wardIds: settings.wardIds,
          leading: sos,
          actions: actions,
        ),
      ),
      HomeTab(
        key: 'centres',
        icon: Icons.night_shelter_outlined,
        selectedIcon: Icons.night_shelter,
        label: s.tabCentres,
        build: (_) => CentresScreen(
          content: content,
          language: language,
          phone: _phone,
          location: _location,
          wardIds: settings.wardIds,
          leading: sos,
          actions: actions,
          showMap: widget.showMaps,
        ),
      ),
    ]);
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
      builder: (_) => ReportWizardScreen(
        services: reporting,
        language: _language,
        police: widget.content?.national(ContactCategory.police),
      ),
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

  /// Saved wards the server no longer offers (e.g. the TEST wards, hidden from the public
  /// since sprint 7) are dropped. If none is left, the setup screen asks for a ward again.
  /// Without a connection nothing changes.
  Future<void> _checkSavedWards() async {
    final settings = _settings;
    if (settings == null) return;
    final Set<int> offered;
    try {
      offered = {for (final ward in await widget.alertsRepository.fetchWards()) ward.id};
    } on AppException {
      return;
    }
    if (!mounted || offered.isEmpty) return;
    final kept = settings.wardIds.where(offered.contains).toList();
    if (kept.length == settings.wardIds.length) return;
    if (kept.isEmpty) {
      setState(() => _chooseWardsAgain = true);
    } else {
      await _save(settings.copyWith(wardIds: kept));
    }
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
        server: widget.server,
        onSaved: (settings) {
          _navigator.currentState?.pop();
          _save(settings);
        },
      ),
    ));
  }

  // --- Server address (Settings > Advanced) ---

  /// Before switching servers: log out on the OLD server (the login, and the link between
  /// this phone and the account, belong to it). Works offline too: then only on the phone.
  Future<void> _beforeServerChange() async {
    final auth = widget.reporting?.auth;
    if (auth == null || !auth.isLoggedIn) return;
    await auth.logout(beforeLogout: widget.push?.unlinkAccount);
  }

  /// After switching: register this phone for push with the new server, and load alerts,
  /// safety content and wards from it.
  Future<void> _onServerChanged() async {
    await widget.settingsStore.clearLastRegistration(); // the new server has not seen this phone yet
    await widget.push?.resync();
    widget.content?.refresh();
    _refreshAlerts.request(); // also reloads the risk card
    _refreshReports.request();
    await _checkSavedWards();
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
