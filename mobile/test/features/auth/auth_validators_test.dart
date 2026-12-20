import 'package:cb_dews_nepal/features/auth/auth_validators.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('phone numbers are normalised like the server does', () {
    expect(normalisePhone('+977 980-1234567'), '9801234567');
    expect(normalisePhone('00977 9801234567'), '9801234567');
    expect(normalisePhone(' 980 123 4567 '), '9801234567');
    expect(normalisePhone('12345'), '12345'); // not a mobile number: left for the check to refuse
  });

  test('phone check', () {
    expect(checkPhone(''), FieldProblem.required);
    expect(checkPhone('9801234567'), isNull);
    expect(checkPhone('+977-9801234567'), isNull);
    expect(checkPhone('8801234567'), FieldProblem.phoneInvalid); // must start with 9
    expect(checkPhone('980123456'), FieldProblem.phoneInvalid); // 9 digits
  });

  test('full name check', () {
    expect(checkFullName('  '), FieldProblem.required);
    expect(checkFullName('A'), FieldProblem.nameTooShort);
    expect(checkFullName('Sita Gurung'), isNull);
  });

  test('new password follows the server rules that can be checked on the phone', () {
    const phone = '9801234567';
    expect(checkNewPassword('', phone: phone), FieldProblem.required);
    expect(checkNewPassword('Ab1-xyz', phone: phone), FieldProblem.passwordTooShort);
    expect(checkNewPassword('12345678901', phone: phone), FieldProblem.passwordAllDigits);
    expect(checkNewPassword('pass1234567', phone: phone), FieldProblem.passwordLikePhone);
    expect(checkNewPassword('Rato-Ban-42', phone: phone), isNull);
    expect(checkLoginPassword(''), FieldProblem.required);
    expect(checkLoginPassword('x'), isNull); // a wrong password is the server's answer
  });

  test('passwords must match', () {
    expect(checkConfirm('Rato-Ban-42', ''), FieldProblem.required);
    expect(checkConfirm('Rato-Ban-42', 'Rato-Ban-43'), FieldProblem.passwordsDiffer);
    expect(checkConfirm('Rato-Ban-42', 'Rato-Ban-42'), isNull);
  });
}
