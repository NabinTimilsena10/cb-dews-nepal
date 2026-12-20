import 'dart:convert';

import '../../core/language.dart';

/// The logged-in person, as the server describes them (login answer, "user").
class AuthUser {
  const AuthUser({required this.id, required this.phone, required this.fullName, required this.language});

  final int id;
  final String phone;
  final String fullName;
  final AppLanguage language;

  factory AuthUser.fromJson(Map<String, dynamic> json) => AuthUser(
        id: json['id'] as int,
        phone: json['phone'] as String,
        fullName: json['full_name'] as String,
        language: json['preferred_language'] == 'en' ? AppLanguage.en : AppLanguage.ne,
      );

  Map<String, Object> toJson() =>
      {'id': id, 'phone': phone, 'full_name': fullName, 'preferred_language': language.name};
}

/// What is kept in secure storage while logged in: the two tokens and who they belong to.
///
/// access: short-lived (15 minutes), sent with each request.
/// refresh: long-lived (30 days), used only to get a new access token. Each refresh also
/// returns a new refresh token and the server cancels the old one ("rotation").
class StoredSession {
  const StoredSession({required this.access, required this.refresh, required this.user});

  final String access;
  final String refresh;
  final AuthUser user;

  StoredSession withTokens(String access, String refresh) =>
      StoredSession(access: access, refresh: refresh, user: user);

  String encode() => jsonEncode({'access': access, 'refresh': refresh, 'user': user.toJson()});

  static StoredSession decode(String text) {
    final json = jsonDecode(text) as Map<String, dynamic>;
    return StoredSession(
      access: json['access'] as String,
      refresh: json['refresh'] as String,
      user: AuthUser.fromJson(json['user'] as Map<String, dynamic>),
    );
  }
}

/// When a JWT stops working, read from its middle part ("exp", seconds since 1970).
/// Null if the token cannot be read; then the server decides (it answers 401).
DateTime? tokenExpiry(String token) {
  final parts = token.split('.');
  if (parts.length != 3) return null;
  try {
    final payload = jsonDecode(utf8.decode(base64Url.decode(base64Url.normalize(parts[1]))));
    final exp = (payload as Map<String, dynamic>)['exp'];
    return exp is int ? DateTime.fromMillisecondsSinceEpoch(exp * 1000, isUtc: true) : null;
  } on FormatException {
    return null;
  }
}
