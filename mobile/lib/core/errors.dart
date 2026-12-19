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
