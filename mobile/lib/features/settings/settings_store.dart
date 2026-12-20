import 'package:shared_preferences/shared_preferences.dart';

import '../../core/language.dart';

/// What the user chose on the setup screen. Only wards are stored, never the
/// phone's location (privacy decision D8).
class UserSettings {
  const UserSettings({required this.language, required this.wardIds});

  final AppLanguage language;
  final List<int> wardIds;

  UserSettings copyWith({AppLanguage? language, List<int>? wardIds}) =>
      UserSettings(language: language ?? this.language, wardIds: wardIds ?? this.wardIds);
}

/// Saves settings on the phone (Android SharedPreferences), so they survive restarts.
class SettingsStore {
  SettingsStore(this._prefs);

  final SharedPreferences _prefs;

  static Future<SettingsStore> open() async => SettingsStore(await SharedPreferences.getInstance());

  static const _languageKey = 'settings.language';
  static const _wardsKey = 'settings.ward_ids';
  static const _registrationKey = 'push.last_registration';
  static const _registeredAtKey = 'push.last_registered_at';
  static const _permissionExplainedKey = 'push.permission_explained';
  static const _serverAddressKey = 'settings.server_address';

  /// The saved settings, or null on first launch (then the setup screen is shown).
  UserSettings? load() {
    final language = _prefs.getString(_languageKey);
    final wards = _prefs.getStringList(_wardsKey);
    if (language == null || wards == null || wards.isEmpty) return null;
    final ids = wards.map(int.tryParse).whereType<int>().toList();
    if (ids.isEmpty) return null;
    return UserSettings(
      language: language == 'en' ? AppLanguage.en : AppLanguage.ne,
      wardIds: ids,
    );
  }

  Future<void> save(UserSettings settings) async {
    await _prefs.setString(_languageKey, settings.language.name);
    await _prefs.setStringList(_wardsKey, [for (final id in settings.wardIds) '$id']);
  }

  // --- Server address (Settings > Advanced) ---

  /// The server chosen by the user, or null for the app's built-in default. It is only an
  /// address, e.g. "http://192.168.1.95"; it is checked again at every start
  /// (ServerSettings.startAddress), because a different build may accept different addresses.
  String? get serverAddress => _prefs.getString(_serverAddressKey);

  Future<void> setServerAddress(String? address) => address == null
      ? _prefs.remove(_serverAddressKey)
      : _prefs.setString(_serverAddressKey, address);

  // --- Push registration bookkeeping (used by DeviceRegistrar) ---

  /// What was last sent to the server successfully, and when.
  String? get lastRegistration => _prefs.getString(_registrationKey);
  DateTime? get lastRegisteredAt {
    final text = _prefs.getString(_registeredAtKey);
    return text == null ? null : DateTime.tryParse(text);
  }

  Future<void> saveLastRegistration(String fingerprint, DateTime at) async {
    await _prefs.setString(_registrationKey, fingerprint);
    await _prefs.setString(_registeredAtKey, at.toUtc().toIso8601String());
  }

  Future<void> clearLastRegistration() async {
    await _prefs.remove(_registrationKey);
    await _prefs.remove(_registeredAtKey);
  }

  /// Whether the "why we need notifications" message was already shown.
  bool get permissionExplained => _prefs.getBool(_permissionExplainedKey) ?? false;
  Future<void> setPermissionExplained() => _prefs.setBool(_permissionExplainedKey, true);
}
