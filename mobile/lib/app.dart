import 'package:material_ui/material_ui.dart';

import 'core/language.dart';
import 'features/alerts/active_alerts_screen.dart';
import 'features/alerts/alerts_repository.dart';
import 'theme/app_theme.dart';

/// The app root: holds the chosen language and shows the Active Alerts screen.
class CbDewsApp extends StatefulWidget {
  const CbDewsApp({super.key, required this.alertsRepository});

  final AlertsRepository alertsRepository;

  @override
  State<CbDewsApp> createState() => _CbDewsAppState();
}

class _CbDewsAppState extends State<CbDewsApp> {
  // Nepali first for pilot-ward citizens. Not saved between launches yet.
  AppLanguage _language = AppLanguage.ne;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'CB-DEWS Nepal',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light(),
      home: ActiveAlertsScreen(
        repository: widget.alertsRepository,
        language: _language,
        onLanguageChanged: (l) => setState(() => _language = l),
      ),
    );
  }
}
