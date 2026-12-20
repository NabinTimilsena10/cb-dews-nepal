/// Rules for the server address the user can set in Settings > Advanced (typed in or read
/// from the QR code that scripts/demo-start.ps1 shows). Pure logic, no network.
///
/// What each build accepts:
///   standard release: https:// only.
///   standard debug:   https://, and http:// to localhost / 127.0.0.1 (adb reverse), the same
///                     as android/app/src/debug/res/xml/network_security_config.xml.
///   lanDemo:          also http:// to a local network address (192.168.x.x, 10.x.x.x,
///                     172.16-31.x.x): the laptop-over-Wi-Fi demo, which has no HTTPS. Never
///                     plain http:// to an internet address, even in this build.
class ServerAddressPolicy {
  const ServerAddressPolicy({required this.allowLanHttp, required this.allowLocalhostHttp});

  factory ServerAddressPolicy.forBuild({required bool isLanDemo, required bool isRelease}) =>
      ServerAddressPolicy(allowLanHttp: isLanDemo, allowLocalhostHttp: isLanDemo || !isRelease);

  /// http:// to a private local network address is allowed (LAN demo build only).
  final bool allowLanHttp;

  /// http:// to this phone itself (localhost, 127.0.0.1) is allowed.
  final bool allowLocalhostHttp;

  /// The scheme assumed when the user types only "192.168.1.95".
  String get defaultScheme => allowLanHttp ? 'http' : 'https';
}

/// Why an address was refused. The settings screen turns this into a sentence.
enum AddressProblem {
  /// Nothing typed.
  empty,

  /// Not an address at all (or an impossible one, e.g. 192.168.1.300).
  invalid,

  /// Not http:// or https:// (e.g. ftp://).
  unsupportedScheme,

  /// Has a path, query or login part, e.g. http://192.168.1.95/api. Only the address is wanted.
  hasPath,

  /// Plain http:// is not allowed in this build: https:// is needed.
  httpsRequired,

  /// LAN demo build: plain http:// only to a local network address, not an internet one.
  httpOnlyOnLocalNetwork,
}

/// The result of [checkServerAddress]: either a cleaned-up [url] or a [problem].
class AddressCheck {
  const AddressCheck.ok(String this.url) : problem = null;
  const AddressCheck.refused(AddressProblem this.problem) : url = null;

  /// e.g. "http://192.168.1.95" or "https://cbdews.example.org:8443", never a trailing "/".
  final String? url;
  final AddressProblem? problem;

  bool get isOk => url != null;
}

/// Checks and cleans up [input] (what was typed or scanned) under [policy].
AddressCheck checkServerAddress(String input, ServerAddressPolicy policy) {
  var text = input.trim();
  if (text.isEmpty) return const AddressCheck.refused(AddressProblem.empty);
  if (!text.contains('://')) text = '${policy.defaultScheme}://$text';

  final uri = Uri.tryParse(text);
  if (uri == null || uri.host.isEmpty || text.contains(' ')) {
    return const AddressCheck.refused(AddressProblem.invalid);
  }
  if (uri.scheme != 'http' && uri.scheme != 'https') {
    return const AddressCheck.refused(AddressProblem.unsupportedScheme);
  }
  if ((uri.path.isNotEmpty && uri.path != '/') || uri.hasQuery || uri.hasFragment || uri.userInfo.isNotEmpty) {
    return const AddressCheck.refused(AddressProblem.hasPath);
  }

  final host = uri.host; // Uri gives it in lower case
  final looksNumeric = RegExp(r'^[0-9.]+$').hasMatch(host);
  final ipv4 = _ipv4(host);
  if (looksNumeric && ipv4 == null) return const AddressCheck.refused(AddressProblem.invalid);

  if (uri.scheme == 'http') {
    final toThisPhone = host == 'localhost' || host == '127.0.0.1';
    final toLocalNetwork = ipv4 != null && _isPrivate(ipv4);
    final allowed = (toThisPhone && policy.allowLocalhostHttp) || (toLocalNetwork && policy.allowLanHttp);
    if (!allowed) {
      return AddressCheck.refused(
        policy.allowLanHttp ? AddressProblem.httpOnlyOnLocalNetwork : AddressProblem.httpsRequired,
      );
    }
  }
  return AddressCheck.ok(Uri(scheme: uri.scheme, host: host, port: uri.hasPort ? uri.port : null).toString());
}

/// The four numbers of an IPv4 address, or null if [host] is not one.
List<int>? _ipv4(String host) {
  final parts = host.split('.');
  if (parts.length != 4) return null;
  final numbers = <int>[];
  for (final part in parts) {
    final n = int.tryParse(part);
    if (n == null || n < 0 || n > 255 || part.isEmpty || part.length > 3) return null;
    numbers.add(n);
  }
  return numbers;
}

/// Private local network ranges (RFC 1918): never reachable from the internet.
bool _isPrivate(List<int> ip) =>
    ip[0] == 10 || (ip[0] == 172 && ip[1] >= 16 && ip[1] <= 31) || (ip[0] == 192 && ip[1] == 168);
