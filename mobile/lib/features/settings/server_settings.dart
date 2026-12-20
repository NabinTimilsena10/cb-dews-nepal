import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../../core/api_client.dart';
import '../../core/errors.dart';
import '../../core/server_address.dart';
import 'settings_store.dart';

/// What "Test connection" found.
enum ConnectionOutcome {
  /// /api/health/ answered {"status": "ok"}: a working CB-DEWS server.
  ok,

  /// The address itself was refused (see [ConnectionResult.problem]); nothing was sent.
  invalidAddress,

  /// No answer: wrong address, the laptop's firewall, or a Wi-Fi that blocks phone-to-laptop traffic.
  unreachable,

  /// Something answered, but not a CB-DEWS server (e.g. a router's web page).
  notCbDews,

  /// The CB-DEWS server answered with an error (e.g. 503: its database is not running).
  serverProblem,
}

class ConnectionResult {
  const ConnectionResult(this.outcome, {this.problem, this.statusCode});
  final ConnectionOutcome outcome;
  final AddressProblem? problem;
  final int? statusCode;
  bool get isOk => outcome == ConnectionOutcome.ok;
}

/// The server address setting (Settings > Advanced): test an address, switch to it, or go
/// back to the default. Every API call of the app goes through the one [ApiClient] that
/// this changes, so after [apply] everything talks to the new server.
class ServerSettings extends ChangeNotifier {
  ServerSettings({
    required this._api,
    required this._store,
    required this.policy,
    required this.defaultAddress,
    required this.isLanDemo,
    http.Client Function()? newHttpClient,
  }) : _newHttpClient = newHttpClient ?? http.Client.new;

  final ApiClient _api;
  final SettingsStore _store;
  final http.Client Function() _newHttpClient;

  /// Which addresses this build accepts.
  final ServerAddressPolicy policy;

  /// The built-in address (AppConfig.apiBaseUrl, http://localhost:8000 in development).
  final String defaultAddress;

  /// True in the LAN demo build: Settings shows the "LAN demo build" label.
  final bool isLanDemo;

  /// Runs before the switch while the app still talks to the old server. The app uses it to
  /// log out there: the login belongs to that server, not to the new one.
  Future<void> Function()? beforeChange;

  /// The server in use now.
  String get current => _api.baseUrl;
  bool get isDefault => current == defaultAddress;

  /// The address to start with: the saved one if this build still accepts it, otherwise
  /// the default (e.g. an http:// address saved by a LAN demo build is never used by a
  /// standard build).
  static String startAddress(SettingsStore store, ServerAddressPolicy policy, String defaultAddress) {
    final saved = store.serverAddress;
    if (saved == null) return defaultAddress;
    final check = checkServerAddress(saved, policy);
    return check.isOk ? check.url! : defaultAddress;
  }

  AddressCheck check(String input) => checkServerAddress(input, policy);

  /// Ask [input]'s /api/health/ whether it is a working CB-DEWS server. Uses its own
  /// short-lived connection: the app keeps using the current server until [apply].
  Future<ConnectionResult> test(String input) async {
    final address = check(input);
    if (!address.isOk) {
      return ConnectionResult(ConnectionOutcome.invalidAddress, problem: address.problem);
    }
    final client = ApiClient(
      baseUrl: address.url!,
      httpClient: _newHttpClient(),
      timeout: const Duration(seconds: 6),
    );
    try {
      final json = await client.getJson('/api/health/');
      final ok = json is Map && json['status'] == 'ok';
      return ConnectionResult(ok ? ConnectionOutcome.ok : ConnectionOutcome.notCbDews);
    } on NetworkException {
      return const ConnectionResult(ConnectionOutcome.unreachable);
    } on ServerException catch (e) {
      // 503 comes from our own health check (database down); 404 means another kind of server.
      return e.statusCode == 404
          ? ConnectionResult(ConnectionOutcome.notCbDews, statusCode: e.statusCode)
          : ConnectionResult(ConnectionOutcome.serverProblem, statusCode: e.statusCode);
    } on AppException {
      return const ConnectionResult(ConnectionOutcome.notCbDews); // e.g. a web page, not JSON
    } finally {
      client.close();
    }
  }

  /// Use [input] from now on (null: back to the default). Returns the address problem if it
  /// is refused, otherwise null. Listeners are told after the switch.
  Future<AddressProblem?> apply(String? input) async {
    final String url;
    if (input == null) {
      url = defaultAddress;
    } else {
      final address = check(input);
      if (!address.isOk) return address.problem;
      url = address.url!;
    }
    if (url == current) return null;
    await beforeChange?.call();
    await _store.setServerAddress(url == defaultAddress ? null : url);
    _api.baseUrl = url;
    notifyListeners();
    return null;
  }
}
