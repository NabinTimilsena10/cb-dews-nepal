import 'package:flutter/foundation.dart';

import '../../core/api_client.dart';
import '../../core/errors.dart';
import '../../core/language.dart';
import 'auth_models.dart';
import 'token_store.dart';

/// Who is logged in, and the only place that sends the login token to the server.
///
/// Alerts never need a login (they use ApiClient directly). Reporting a hazard and
/// "My reports" do: they call [authorized], which adds a fresh access token, and if the
/// server still says 401, refreshes once and tries again.
///
/// Screens listen to this (ChangeNotifier) to show "Log in" or the user's name.
class AuthSession extends ChangeNotifier {
  AuthSession(this._api, this._store, {DateTime Function()? clock}) : _clock = clock ?? DateTime.now;

  final ApiClient _api;
  final TokenStore _store;
  final DateTime Function() _clock;

  StoredSession? _session;
  Future<String>? _refreshing; // the refresh in progress, shared by everyone who needs it

  /// True once after start if a saved login could not be read (broken storage after a
  /// reinstall or restore). The app shows "please log in again" and calls [lostSessionShown].
  bool sessionLost = false;

  /// Refresh a little before the access token runs out, so a request does not fail midway.
  static const _refreshMargin = Duration(seconds: 30);

  AuthUser? get user => _session?.user;
  bool get isLoggedIn => _session != null;

  /// Load the saved login at app start.
  Future<void> restore() async {
    _session = await _store.load(onLost: () => sessionLost = true);
    notifyListeners();
  }

  void lostSessionShown() => sessionLost = false;

  /// Create a citizen account, then log in with it.
  Future<AuthUser> register({
    required String phone,
    required String fullName,
    required String password,
    required AppLanguage language,
  }) async {
    await _api.postJson('/api/auth/register/', {
      'phone': phone,
      'full_name': fullName,
      'password': password,
      'preferred_language': language.name,
    });
    return login(phone: phone, password: password);
  }

  Future<AuthUser> login({required String phone, required String password}) async {
    final json = await _api.postJson('/api/auth/login/', {'phone': phone, 'password': password});
    final StoredSession session;
    try {
      final map = json as Map<String, dynamic>;
      session = StoredSession(
        access: map['access'] as String,
        refresh: map['refresh'] as String,
        user: AuthUser.fromJson(map['user'] as Map<String, dynamic>),
      );
    } on TypeError catch (e) {
      throw DataFormatException('bad login answer: $e');
    }
    await _store.save(session);
    _session = session;
    sessionLost = false;
    notifyListeners();
    return session.user;
  }

  /// Log out on this phone. [beforeLogout] runs first with a valid access token (used to
  /// unlink the push device from the account). The server is asked to cancel the refresh
  /// token; if the phone is offline, the login is removed from the phone anyway.
  Future<void> logout({Future<void> Function(String accessToken)? beforeLogout}) async {
    final session = _session;
    if (session == null) return;
    try {
      if (beforeLogout != null) await beforeLogout(await accessToken());
      await _api.postJson('/api/auth/logout/', {'refresh': _session?.refresh ?? session.refresh});
    } on AppException catch (e) {
      debugPrint('Logout on the server did not complete ($e); logging out on the phone anyway.');
    }
    await _endSession();
  }

  /// A valid access token, refreshed first if it is about to expire.
  /// Throws UnauthorizedException if not logged in or the login has ended.
  Future<String> accessToken() async {
    final session = _session;
    if (session == null) throw const UnauthorizedException('not logged in');
    final expiry = tokenExpiry(session.access);
    if (expiry != null && _clock().toUtc().add(_refreshMargin).isAfter(expiry)) return _refresh();
    return session.access;
  }

  /// Run [call] as the logged-in user. On 401, refresh the tokens once and try again.
  Future<T> authorized<T>(Future<T> Function(String accessToken) call) async {
    final token = await accessToken();
    try {
      return await call(token);
    } on UnauthorizedException {
      if (_session == null) rethrow;
      // The token may have been refreshed by someone else meanwhile; if not, refresh now.
      final current = _session!.access;
      return call(current != token ? current : await _refresh());
    }
  }

  /// Get new tokens with the refresh token. Several callers at once share one request:
  /// the server cancels a refresh token once it is used, so a second, parallel refresh
  /// with the same token would fail and log the user out.
  Future<String> _refresh() => _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);

  Future<String> _doRefresh() async {
    final session = _session;
    if (session == null) throw const UnauthorizedException('not logged in');
    final Object? json;
    try {
      json = await _api.postJson('/api/auth/refresh/', {'refresh': session.refresh});
    } on UnauthorizedException {
      // The refresh token expired or was cancelled: the login has really ended.
      await _endSession();
      rethrow;
    }
    if (json is! Map<String, dynamic> || json['access'] is! String) {
      throw const DataFormatException('bad refresh answer');
    }
    final access = json['access'] as String;
    final refresh = json['refresh'] as String? ?? session.refresh; // rotation gives a new one
    final updated = session.withTokens(access, refresh);
    await _store.save(updated);
    if (_session != null) _session = updated; // not if logged out meanwhile
    return access;
  }

  Future<void> _endSession() async {
    await _store.clear();
    _session = null;
    notifyListeners();
  }
}
