/// Checks for the login and register forms. They mirror the server's rules
/// (backend/apps/accounts/fields.py and the Django password validators) so most mistakes
/// are caught before sending; the server still checks everything and its answer wins.
library;

/// The problems a form field can have. Turned into words by AuthStrings.
enum FieldProblem { required, phoneInvalid, nameTooShort, passwordTooShort, passwordAllDigits, passwordLikePhone, passwordsDiffer }

/// "+977 980-0000000" -> "9800000000", like the server's normalise_phone.
String normalisePhone(String input) {
  final compact = input.replaceAll(RegExp(r'[\s-]'), '');
  final match = RegExp(r'^(?:\+977|00977|977)?(9[0-9]{9})$').firstMatch(compact);
  return match?.group(1) ?? compact;
}

FieldProblem? checkPhone(String input) {
  if (input.trim().isEmpty) return FieldProblem.required;
  return RegExp(r'^9[0-9]{9}$').hasMatch(normalisePhone(input)) ? null : FieldProblem.phoneInvalid;
}

FieldProblem? checkFullName(String input) {
  final name = input.trim();
  if (name.isEmpty) return FieldProblem.required;
  return name.length < 2 ? FieldProblem.nameTooShort : null;
}

/// For login: only "not empty" (a wrong password is the server's answer).
FieldProblem? checkLoginPassword(String input) => input.isEmpty ? FieldProblem.required : null;

/// For a new account: at least 8 characters, not only digits, not the phone number.
FieldProblem? checkNewPassword(String password, {required String phone}) {
  if (password.isEmpty) return FieldProblem.required;
  if (password.length < 8) return FieldProblem.passwordTooShort;
  if (RegExp(r'^[0-9]+$').hasMatch(password)) return FieldProblem.passwordAllDigits;
  final number = normalisePhone(phone);
  if (number.length >= 6 && password.contains(number.substring(number.length - 6))) {
    return FieldProblem.passwordLikePhone;
  }
  return null;
}

FieldProblem? checkConfirm(String password, String confirm) {
  if (confirm.isEmpty) return FieldProblem.required;
  return password == confirm ? null : FieldProblem.passwordsDiffer;
}
