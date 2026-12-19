import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'core/api_client.dart';
import 'core/config.dart';
import 'features/alerts/alerts_repository.dart';

/// Entry point: check the config, build the API client and start the app.
void main() {
  AppConfig.checkForRelease();
  final api = ApiClient(baseUrl: AppConfig.apiBaseUrl);
  runApp(CbDewsApp(alertsRepository: AlertsRepository(api)));
}
