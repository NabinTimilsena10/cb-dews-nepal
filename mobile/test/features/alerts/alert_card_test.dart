import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/alerts/models/alert.dart';
import 'package:cb_dews_nepal/features/alerts/models/ward.dart';
import 'package:cb_dews_nepal/features/alerts/widgets/alert_card.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../fixtures.dart';

Future<void> pumpCard(WidgetTester tester, Alert alert, AppLanguage language) {
  return tester.pumpWidget(
    MaterialApp(
      home: Scaffold(
        body: SingleChildScrollView(
          child: AlertCard(
            alert: alert,
            language: language,
            wards: const {1: Ward(id: 1, nameEn: 'Demo Ward A', nameNe: 'डेमो वडा A')},
          ),
        ),
      ),
    ),
  );
}

void main() {
  testWidgets('shows severity label + icon and the SIMULATED badge (English)', (tester) async {
    await pumpCard(tester, Alert.fromJson(simulatedAlertJson()), AppLanguage.en);

    expect(find.text('Moderate'), findsOneWidget); // severity as text, not only colour
    expect(find.byIcon(Icons.warning_amber), findsOneWidget); // severity icon
    expect(find.text('DEMO – NOT REAL'), findsOneWidget); // simulated banner
    expect(find.byIcon(Icons.science), findsOneWidget);
    expect(find.text('Flood'), findsOneWidget);
    // Ward 1 has a name, ward 2 does not and falls back to its id.
    expect(find.text('Wards: Demo Ward A, Ward #2'), findsOneWidget);
    // 15:37 UTC = 21:22 Nepal time.
    expect(find.text('Expires: 19 Dec 2026, 21:22 NPT'), findsOneWidget);
  });

  testWidgets('shows Nepali labels when Nepali is chosen', (tester) async {
    await pumpCard(tester, Alert.fromJson(simulatedAlertJson()), AppLanguage.ne);

    expect(find.text('मध्यम'), findsOneWidget);
    expect(find.text('डेमो – वास्तविक होइन'), findsOneWidget);
    expect(find.text('वडा: डेमो वडा A, वडा #२'), findsOneWidget);
  });

  testWidgets('a non-simulated alert has no DEMO badge but shows its source', (tester) async {
    final json = simulatedAlertJson()
      ..['source_type'] = 'ADMIN'
      ..['source_name'] = ''
      ..['severity'] = 'CRITICAL';
    await pumpCard(tester, Alert.fromJson(json), AppLanguage.en);

    expect(find.text('DEMO – NOT REAL'), findsNothing);
    expect(find.text('Critical'), findsOneWidget);
    expect(find.byIcon(Icons.dangerous), findsOneWidget);
    expect(find.text('Source: Issued by CB-DEWS staff'), findsOneWidget);
  });
}
