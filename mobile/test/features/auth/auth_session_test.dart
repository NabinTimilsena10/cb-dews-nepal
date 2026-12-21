import 'dart:async';
import 'dart:convert';

import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/features/auth/auth_models.dart';
import 'package:cb_dews_nepal/features/auth/auth_session.dart';
import 'package:cb_dews_nepal/features/auth/token_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../../fakes.dart';

void main() {
  final soon = DateTime.now().add(const Duration(seconds: 10)); // inside the 30 s margin
  final later = DateTime.now().add(const Duration(hours: 1));

  test('login keeps the tokens and user in secure storage', () async {
    final server = FakeServer((_) async => json({'access': fakeJwt(later), 'refresh': 'r1', 'user': testUser}));
    final (session, secure) = await loggedInSession(server);
    expect(session.isLoggedIn, isTrue);
    expect(session.user!.fullName, 'Test Citizen');
    expect(session.user!.language, AppLanguage.en);
    final saved = StoredSession.decode(secure.values['auth.session']!);
    expect(saved.refresh, 'refresh-1');
  });

  test('register sends the form, then logs in with the same phone and password', () async {
    final server = FakeServer((request) async => request.url.path == '/api/auth/register/'
        ? json({'id': 7, 'phone': '9812345678', 'full_name': 'Test Citizen', 'preferred_language': 'ne', 'role': 'CITIZEN'}, 201)
        : json({'access': fakeJwt(later), 'refresh': 'r1', 'user': testUser}));
    SharedPreferences.setMockInitialValues({});
    final session = AuthSession(server.client(), TokenStore(MemorySecureStore(), await SharedPreferences.getInstance()));
    await session.register(phone: '9812345678', fullName: 'Test Citizen', password: 'Rato-Ban-42', language: AppLanguage.ne);

    expect(server.paths, ['/api/auth/register/', '/api/auth/login/']);
    expect(jsonDecode(server.requests.first.body), {
      'phone': '9812345678', 'full_name': 'Test Citizen', 'password': 'Rato-Ban-42', 'preferred_language': 'ne',
    });
    expect(session.isLoggedIn, isTrue);
  });

  test('register errors from the server keep the field names', () async {
    final server = FakeServer((_) async => json({'phone': ['A user with this phone number already exists.']}, 400));
    SharedPreferences.setMockInitialValues({});
    final session = AuthSession(server.client(), TokenStore(MemorySecureStore(), await SharedPreferences.getInstance()));
    final error = await session
        .register(phone: '9812345678', fullName: 'X Y', password: 'Rato-Ban-42', language: AppLanguage.en)
        .then<Object?>((_) => null, onError: (Object e) => e);
    expect(error, isA<ValidationException>());
    expect((error! as ValidationException).fieldErrors['phone'], ['A user with this phone number already exists.']);
    expect(session.isLoggedIn, isFalse);
  });

  test('an access token about to expire is refreshed first, and the new refresh token kept', () async {
    final server = FakeServer((_) async => json({'access': fakeJwt(later, id: 'new'), 'refresh': 'refresh-2'}));
    final (session, secure) = await loggedInSession(server);
    // Make the saved access token one that expires in 10 s.
    server.handler = (_) async => json({'access': fakeJwt(soon), 'refresh': 'refresh-1', 'user': testUser});
    await session.login(phone: '9812345678', password: 'x');
    server.handler = (_) async => json({'access': fakeJwt(later, id: 'new'), 'refresh': 'refresh-2'});
    server.requests.clear();

    final token = await session.accessToken();
    expect(token, fakeJwt(later, id: 'new'));
    expect(server.paths, ['/api/auth/refresh/']);
    expect(jsonDecode(server.requests.single.body), {'refresh': 'refresh-1'});
    expect(StoredSession.decode(secure.values['auth.session']!).refresh, 'refresh-2');
  });

  test('several requests at once share ONE refresh (the server cancels a used refresh token)', () async {
    final gate = Completer<void>();
    final server = FakeServer((_) async {
      await gate.future;
      return json({'access': fakeJwt(later, id: 'new'), 'refresh': 'refresh-2'});
    });
    final (session, _) = await loggedInSession(server);
    server.handler = (_) async => json({'access': fakeJwt(soon), 'refresh': 'refresh-1', 'user': testUser});
    await session.login(phone: '9812345678', password: 'x');
    server.handler = (_) async {
      await gate.future;
      return json({'access': fakeJwt(later, id: 'new'), 'refresh': 'refresh-2'});
    };
    server.requests.clear();

    final results = Future.wait([session.accessToken(), session.accessToken(), session.accessToken()]);
    gate.complete();
    expect((await results).toSet(), {fakeJwt(later, id: 'new')});
    expect(server.paths, ['/api/auth/refresh/']);
  });

  test('a 401 is answered by one refresh and one retry', () async {
    var calls = 0;
    final server = FakeServer((request) async {
      if (request.url.path == '/api/auth/refresh/') return json({'access': fakeJwt(later, id: 'new'), 'refresh': 'r2'});
      calls++;
      return request.headers['Authorization'] == 'Bearer ${fakeJwt(later, id: 'new')}'
          ? json([])
          : json({'detail': 'Given token not valid'}, 401);
    });
    final (session, _) = await loggedInSession(server);
    final api = server.client();
    final answer = await session.authorized((token) => api.getJson('/api/reports/mine/', accessToken: token));
    expect(answer, []);
    expect(calls, 2);
    expect(server.paths.where((p) => p == '/api/auth/refresh/'), hasLength(1));
  });

  test('a refused refresh token ends the login', () async {
    final server = FakeServer((_) async => json({'detail': 'Token is blacklisted'}, 401));
    final (session, secure) = await loggedInSession(server);
    server.handler = (_) async => json({'access': fakeJwt(soon), 'refresh': 'r1', 'user': testUser});
    await session.login(phone: '9812345678', password: 'x');
    server.handler = (_) async => json({'detail': 'Token is blacklisted'}, 401);

    await expectLater(session.accessToken(), throwsA(isA<UnauthorizedException>()));
    expect(session.isLoggedIn, isFalse);
    expect(secure.values, isEmpty);
  });

  // The server's answer when a staff account (coordinator, authority, admin) uses the app.
  final staffRefused = {
    'code': 'staff_use_dashboard',
    'detail': 'Staff accounts cannot log in to the app. Please use the authority dashboard. '
        'To report hazards, register a separate citizen account.',
    'detail_ne': 'कर्मचारी खाताबाट एपमा लगइन गर्न मिल्दैन।',
  };

  test('a staff account is refused at login with its own reason, and nothing is saved', () async {
    final server = FakeServer((_) async => json(staffRefused, 401));
    SharedPreferences.setMockInitialValues({});
    final secure = MemorySecureStore();
    final session = AuthSession(server.client(), TokenStore(secure, await SharedPreferences.getInstance()));

    final error = await session.login(phone: '9812345678', password: 'x').then<Object?>((_) => null, onError: (Object e) => e);

    expect(error, isA<UnauthorizedException>());
    expect((error! as UnauthorizedException).isStaffAccount, isTrue);
    expect(session.isLoggedIn, isFalse);
    expect(secure.values, isEmpty);
  });

  test('an old staff login ends at the next refresh, with the staff reason', () async {
    final server = FakeServer((_) async => json({'access': fakeJwt(soon), 'refresh': 'r1', 'user': testUser}));
    final (session, secure) = await loggedInSession(server);
    await session.login(phone: '9812345678', password: 'x'); // an access token that runs out in 10 s
    server.handler = (_) async => json(staffRefused, 401);

    final error = await session.accessToken().then<Object?>((_) => null, onError: (Object e) => e);

    expect((error! as UnauthorizedException).isStaffAccount, isTrue);
    expect(session.isLoggedIn, isFalse);
    expect(secure.values, isEmpty);
  });

  test('the staff message is shown in English and Nepali; other 401s keep their own text', () {
    const staff = UnauthorizedException('', UnauthorizedException.staffAccount);
    expect(AppStrings(AppLanguage.en).errorMessage(staff),
        'Staff accounts cannot log in to the app. Please use the authority dashboard. '
        'To report hazards, register a separate citizen account.');
    expect(AppStrings(AppLanguage.ne).errorMessage(staff), contains('अधिकारी ड्यासबोर्ड'));
    expect(AppStrings(AppLanguage.en).errorMessage(const UnauthorizedException('Token is blacklisted')),
        'Your login has ended. Please log in again.');
  });

  test('no network during refresh keeps the login (it is tried again later)', () async {
    final server = FakeServer((_) async => throw http.ClientException('offline'));
    final (session, _) = await loggedInSession(server);
    server.handler = (_) async => json({'access': fakeJwt(soon), 'refresh': 'r1', 'user': testUser});
    await session.login(phone: '9812345678', password: 'x');
    server.handler = (_) async => throw http.ClientException('offline');

    await expectLater(session.accessToken(), throwsA(isA<NetworkException>()));
    expect(session.isLoggedIn, isTrue);
  });

  test('logout unlinks the device, cancels the refresh token, and clears the phone', () async {
    final server = FakeServer((_) async => json(null, 200));
    final (session, secure) = await loggedInSession(server);
    String? unlinkedWith;
    await session.logout(beforeLogout: (token) async => unlinkedWith = token);

    expect(unlinkedWith, isNotNull);
    expect(server.paths, ['/api/auth/logout/']);
    expect(jsonDecode(server.requests.single.body), {'refresh': 'refresh-1'});
    expect(session.isLoggedIn, isFalse);
    expect(secure.values, isEmpty);
  });

  test('logout works offline too', () async {
    final server = FakeServer((_) async => throw http.ClientException('offline'));
    final (session, secure) = await loggedInSession(server);
    await session.logout();
    expect(session.isLoggedIn, isFalse);
    expect(secure.values, isEmpty);
  });

  test('restore loads the saved login after a restart', () async {
    final server = FakeServer((_) async => json({}));
    final (first, secure) = await loggedInSession(server);
    final prefs = await SharedPreferences.getInstance();
    final second = AuthSession(server.client(), TokenStore(secure, prefs));
    await second.restore();
    expect(second.user!.id, first.user!.id);
    expect(second.sessionLost, isFalse);
  });

  test('"decryption failed" after a reinstall: storage cleared and the user asked to log in again', () async {
    final server = FakeServer((_) async => json({}));
    final (_, secure) = await loggedInSession(server);
    secure.failReads = true; // the Keystore key is gone
    final prefs = await SharedPreferences.getInstance();
    final restarted = AuthSession(server.client(), TokenStore(secure, prefs));
    await restarted.restore();

    expect(restarted.isLoggedIn, isFalse);
    expect(restarted.sessionLost, isTrue); // the app shows "please log in again"
    expect(prefs.getBool('auth.had_session'), isNull); // said only once

    final again = AuthSession(server.client(), TokenStore(secure..failReads = false, prefs));
    await again.restore();
    expect(again.sessionLost, isFalse);
  });

  test('never logged in: nothing is "lost"', () async {
    SharedPreferences.setMockInitialValues({});
    final session = AuthSession(FakeServer((_) async => json({})).client(),
        TokenStore(MemorySecureStore(), await SharedPreferences.getInstance()));
    await session.restore();
    expect(session.isLoggedIn, isFalse);
    expect(session.sessionLost, isFalse);
  });

  test('token expiry is read from the JWT', () {
    final exp = DateTime.utc(2026, 12, 19, 10, 0, 0);
    expect(tokenExpiry(fakeJwt(exp)), exp);
    expect(tokenExpiry('not-a-jwt'), isNull);
  });
}
