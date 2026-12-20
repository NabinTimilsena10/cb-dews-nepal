import 'dart:typed_data';

import '../../core/api_client.dart';
import '../../core/errors.dart';
import '../auth/auth_session.dart';
import 'report_draft.dart';
import 'report_models.dart';

/// The reports API. Sending and "My reports" need a login (through AuthSession);
/// the ward preview does not.
class ReportsRepository {
  ReportsRepository(this._api, this._auth);

  final ApiClient _api;
  final AuthSession _auth;

  /// POST /api/reports/ with the photos, as account [ownerId]. 201 = new; 200 = it had
  /// already arrived (same client_ref), which counts as sent too.
  ///
  /// Refuses (UnauthorizedException, nothing is uploaded) unless [ownerId] is the account
  /// logged in right now, so a report is never sent under someone else's login.
  Future<MyReport> submit(ReportDraft draft, List<Uint8List> photos, {required int ownerId}) async {
    _checkOwner(ownerId);
    final json = await _auth.authorized(
      (token) {
        _checkOwner(ownerId); // again, with the token in hand (the login may have changed meanwhile)
        return _api.postMultipart(
        '/api/reports/',
        fields: draft.toFields(),
        files: [
          for (var i = 0; i < photos.length; i++)
            UploadFile(field: 'photos', filename: 'photo_${i + 1}.jpg', bytes: photos[i]),
        ],
        accessToken: token,
        );
      },
    );
    return _report(json);
  }

  void _checkOwner(int ownerId) {
    if (_auth.user?.id != ownerId) {
      throw const UnauthorizedException('this report belongs to another account');
    }
  }

  /// The user's own reports, newest first.
  Future<List<MyReport>> mine() async {
    final json = await _auth.authorized((token) => _api.getJson('/api/reports/mine/', accessToken: token));
    if (json is! List) throw const DataFormatException('expected a list of reports');
    return [for (final item in json) _report(item)];
  }

  /// One photo (or its thumbnail) of the user's own report.
  Future<Uint8List> photo(String path) => _auth.authorized((token) => _api.getBytes(path, accessToken: token));

  /// The ward that contains the point, or null if no ward does. Public, no login.
  Future<WardAtPoint?> wardAt(double latitude, double longitude) async {
    try {
      final json = await _api.getJson(
        '/api/wards/locate/?lat=${latitude.toStringAsFixed(6)}&lng=${longitude.toStringAsFixed(6)}',
      );
      return WardAtPoint.fromGeoJsonFeature(json as Map<String, dynamic>);
    } on ServerException catch (e) {
      if (e.statusCode == 404) return null; // outside every ward
      rethrow;
    } on TypeError catch (e) {
      throw DataFormatException('bad ward answer: $e');
    }
  }

  MyReport _report(Object? json) {
    try {
      return MyReport.fromJson(json as Map<String, dynamic>);
    } on TypeError catch (e) {
      throw DataFormatException('bad report: $e');
    } on FormatException catch (e) {
      throw DataFormatException('bad report date: $e');
    }
  }
}
