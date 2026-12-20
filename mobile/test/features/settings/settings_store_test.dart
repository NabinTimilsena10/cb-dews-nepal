import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/settings/settings_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<SettingsStore> storeWith([Map<String, Object> values = const {}]) async {
  SharedPreferences.setMockInitialValues(values); // in-memory, no real phone storage
  return SettingsStore.open();
}

void main() {
  test('first launch has no settings', () async {
    expect((await storeWith()).load(), isNull);
  });

  test('saved settings are loaded again', () async {
    final store = await storeWith();
    await store.save(const UserSettings(language: AppLanguage.en, wardIds: [2, 1]));

    final again = await SettingsStore.open(); // like restarting the app
    final loaded = again.load()!;
    expect(loaded.language, AppLanguage.en);
    expect(loaded.wardIds, [2, 1]);
  });

  test('settings without wards count as not set up', () async {
    final store = await storeWith({'settings.language': 'ne', 'settings.ward_ids': <String>[]});
    expect(store.load(), isNull);
  });

  test('unknown language falls back to Nepali, bad ward ids are skipped', () async {
    final store = await storeWith({'settings.language': 'xx', 'settings.ward_ids': ['1', 'oops']});
    final loaded = store.load()!;
    expect(loaded.language, AppLanguage.ne);
    expect(loaded.wardIds, [1]);
  });

  test('permission explanation is remembered', () async {
    final store = await storeWith();
    expect(store.permissionExplained, isFalse);
    await store.setPermissionExplained();
    expect(store.permissionExplained, isTrue);
  });

  test('server address: none by default, saved, and cleared again', () async {
    final store = await storeWith();
    expect(store.serverAddress, isNull);

    await store.setServerAddress('http://192.168.1.95');
    expect((await SettingsStore.open()).serverAddress, 'http://192.168.1.95'); // survives a restart

    await store.setServerAddress(null);
    expect(store.serverAddress, isNull);
  });
}
