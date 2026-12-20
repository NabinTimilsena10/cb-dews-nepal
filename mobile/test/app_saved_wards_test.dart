import 'package:cb_dews_nepal/app.dart';
import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/settings/settings_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fake_api.dart';

/// A phone saved as subscribed to Demo Ward A (id 1) before the TEST wards were hidden: the
/// server no longer offers it, so the app asks for a ward again instead of keeping a hidden one.
void main() {
  Map<String, Object?> pokhara9() => {
        'id': 9,
        'type': 'Feature',
        'geometry': null,
        'properties': {
          'name_en': 'Pokhara-9', 'name_ne': 'पोखरा-९', 'data_source': 'OPEN_DATA', 'is_test': false,
          'source_name': 'OpenStreetMap', 'licence': 'ODbL 1.0 - © OpenStreetMap contributors',
        },
      };

  Future<SettingsStore> savedWith(List<int> wardIds) async {
    SharedPreferences.setMockInitialValues({});
    final store = SettingsStore(await SharedPreferences.getInstance());
    await store.save(UserSettings(language: AppLanguage.en, wardIds: wardIds));
    return store;
  }

  Widget app(SettingsStore store) => CbDewsApp(
        alertsRepository: repoWith((request) async => request.url.path == '/api/wards/'
            ? jsonResponse({'type': 'FeatureCollection', 'features': [pokhara9()]})
            : jsonResponse(<Object>[])),
        settingsStore: store,
        showMaps: false,
      );

  testWidgets('a saved ward that is no longer offered: setup asks again, with the boundary source', (tester) async {
    final store = await savedWith([1]);
    await tester.pumpWidget(app(store));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('setup.notice')), findsOneWidget);
    expect(find.textContaining('Please choose your ward again'), findsOneWidget);
    expect(find.textContaining('Ward boundaries: OpenStreetMap'), findsOneWidget);

    await tester.tap(find.text('Pokhara-9'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Save'));
    await tester.pumpAndSettle();

    expect(store.load()!.wardIds, [9]);
    expect(find.byKey(const Key('setup.notice')), findsNothing);
  });

  testWidgets('saved wards that are still offered: nothing changes', (tester) async {
    final store = await savedWith([9]);
    await tester.pumpWidget(app(store));
    await tester.pumpAndSettle();

    expect(find.byKey(const Key('setup.notice')), findsNothing);
    expect(store.load()!.wardIds, [9]);
  });
}
