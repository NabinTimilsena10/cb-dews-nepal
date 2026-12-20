import 'package:material_ui/material_ui.dart';

import 'bootstrap.dart';

/// Entry point. Everything is set up in bootstrap.dart (also used by the on-phone test).
Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(await buildApp());
}
