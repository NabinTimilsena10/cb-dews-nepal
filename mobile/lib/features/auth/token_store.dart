import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'auth_models.dart';

/// The few operations the app needs from encrypted storage. A small interface so tests can
/// use an in-memory version instead of the phone's Android Keystore.
abstract class SecureStore {
  Future<String?> read(String key);
  Future<void> write(String key, String value);
  Future<void> deleteAll();
}

/// Android: values are encrypted with a key kept in the Android Keystore.
///
/// The known problem: after the app is reinstalled, or its data is restored from a backup
/// onto a new phone, the stored values can no longer be decrypted (the Keystore key is
/// gone), and reading throws. resetOnError makes the plugin wipe the broken values itself;
/// as a second safety net, read() also wipes and returns null on any platform error.
/// The secure storage files are also left out of Android backups (see
/// android/app/src/main/res/xml/backup_rules.xml and data_extraction_rules.xml).
class FlutterSecureStore implements SecureStore {
  FlutterSecureStore([FlutterSecureStorage? storage])
      : _storage = storage ?? const FlutterSecureStorage(aOptions: AndroidOptions(resetOnError: true));

  final FlutterSecureStorage _storage;

  @override
  Future<String?> read(String key) async {
    try {
      return await _storage.read(key: key);
    } on PlatformException catch (e) {
      debugPrint('Secure storage could not be read ($e); clearing it.');
      await deleteAll();
      return null;
    }
  }

  @override
  Future<void> write(String key, String value) => _storage.write(key: key, value: value);

  @override
  Future<void> deleteAll() async {
    try {
      await _storage.deleteAll();
    } on PlatformException catch (e) {
      debugPrint('Secure storage could not be cleared: $e');
    }
  }
}

/// Keeps the login (tokens + user) in secure storage.
///
/// Also keeps a plain, non-secret flag "had a session" in SharedPreferences. If that flag is
/// set but the secure storage is empty, the login was lost (broken storage after a reinstall
/// or restore), so the app can say "please log in again" instead of silently logging out.
class TokenStore {
  TokenStore(this._secure, this._prefs);

  final SecureStore _secure;
  final SharedPreferences _prefs;

  static const _sessionKey = 'auth.session';
  static const _hadSessionKey = 'auth.had_session';

  /// The saved login, or null. [onLost] is called if a login was there and is now unreadable.
  Future<StoredSession?> load({VoidCallback? onLost}) async {
    final text = await _secure.read(_sessionKey);
    if (text != null) {
      try {
        return StoredSession.decode(text);
      } on Object catch (e) {
        debugPrint('Saved login is damaged ($e); clearing it.');
      }
    }
    if (_prefs.getBool(_hadSessionKey) ?? false) {
      await clear();
      onLost?.call();
    }
    return null;
  }

  Future<void> save(StoredSession session) async {
    await _secure.write(_sessionKey, session.encode());
    await _prefs.setBool(_hadSessionKey, true);
  }

  Future<void> clear() async {
    await _secure.deleteAll();
    await _prefs.remove(_hadSessionKey);
  }
}
