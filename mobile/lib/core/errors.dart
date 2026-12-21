/// The kinds of problems the app can hit when talking to the server.
///
/// Screens turn these into friendly messages in Nepali or English
/// (see AppStrings.errorMessage), so users never see raw technical errors.
sealed class AppException implements Exception {
  const AppException();
}

/// No connection: server down, wrong address, phone offline, or timeout.
class NetworkException extends AppException {
  const NetworkException([this.detail = '']);
  final String detail;

  @override
  String toString() => 'NetworkException: $detail';
}

/// The server answered, but with an error status such as 404 or 500.
class ServerException extends AppException {
  const ServerException(this.statusCode);
  final int statusCode;

  @override
  String toString() => 'ServerException: HTTP $statusCode';
}

/// The server answered, but the data was not in the shape we expected.
class DataFormatException extends AppException {
  const DataFormatException(this.detail);
  final String detail;

  @override
  String toString() => 'DataFormatException: $detail';
}

/// HTTP 400: the server refused what was sent and said why.
/// [fieldErrors] maps a field ("phone", "password", ...) to the server's messages for it;
/// [general] holds messages not about one field ("detail" and "non_field_errors").
class ValidationException extends AppException {
  const ValidationException({this.fieldErrors = const {}, this.general = const []});
  final Map<String, List<String>> fieldErrors;
  final List<String> general;

  /// Every message, general ones first. Used when a screen has no place for a field's error.
  List<String> get allMessages => [...general, for (final m in fieldErrors.values) ...m];

  @override
  String toString() => 'ValidationException: $general $fieldErrors';
}

/// HTTP 429: too many requests (e.g. more than 5 reports in an hour). [retryAfter] is the
/// wait the server asked for, if it said.
class RateLimitedException extends AppException {
  const RateLimitedException([this.retryAfter]);
  final Duration? retryAfter;

  @override
  String toString() => 'RateLimitedException: retry after $retryAfter';
}

/// HTTP 401: not logged in, wrong password, or the login has expired.
/// [message] is the server's reason (e.g. "No active account found with the given credentials").
class UnauthorizedException extends AppException {
  const UnauthorizedException([this.message = '', this.code]);
  final String message;

  /// The server's reason code, if it gave one (e.g. [staffAccount]).
  final String? code;

  /// The app is for citizens only: a staff account (coordinator, authority, admin) is refused at
  /// login, and an old staff login ends at the next token refresh. Staff use the web dashboard.
  static const staffAccount = 'staff_use_dashboard';
  bool get isStaffAccount => code == staffAccount;

  @override
  String toString() => 'UnauthorizedException: $message';
}
