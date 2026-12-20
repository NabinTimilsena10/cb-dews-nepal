import '../../core/language.dart';
import 'auth_validators.dart';

/// Account words in Nepali and English (decision D7).
class AuthStrings {
  const AuthStrings(this.language);
  final AppLanguage language;

  bool get _ne => language == AppLanguage.ne;

  String get logIn => _ne ? 'लगइन' : 'Log in';
  String get register => _ne ? 'खाता खोल्नुहोस्' : 'Register';
  String get logOut => _ne ? 'लगआउट' : 'Log out';
  String get account => _ne ? 'खाता' : 'Account';
  String get phone => _ne ? 'मोबाइल नम्बर' : 'Mobile number';
  String get phoneHint => _ne ? '९८XXXXXXXX' : '98XXXXXXXX';
  String get fullName => _ne ? 'पूरा नाम' : 'Full name';
  String get password => _ne ? 'पासवर्ड' : 'Password';
  String get confirmPassword => _ne ? 'पासवर्ड फेरि लेख्नुहोस्' : 'Repeat password';
  String get passwordHelp => _ne
      ? 'कम्तीमा ८ अक्षर। अंक मात्र वा मोबाइल नम्बर नराख्नुहोस्।'
      : 'At least 8 characters. Not only digits, not your phone number.';
  String get messageLanguage => _ne ? 'सन्देशको भाषा' : 'Language for messages';
  String get showPassword => _ne ? 'पासवर्ड देखाउनुहोस्' : 'Show password';
  String get hidePassword => _ne ? 'पासवर्ड लुकाउनुहोस्' : 'Hide password';
  String get loginNeededTitle => _ne ? 'सूचना पठाउन लगइन गर्नुहोस्' : 'Log in to send a report';
  String get loginNeededReason => _ne
      ? 'अधिकारीले तपाईंसँग सम्पर्क गर्न र तपाईंलाई नतिजा बताउन सकून् भनेर खाता चाहिन्छ। चेतावनी हेर्न लगइन चाहिँदैन।'
      : 'An account lets the authority contact you and tell you the result. You do not need one to see alerts.';
  String get wrongLogin => _ne ? 'मोबाइल नम्बर वा पासवर्ड मिलेन।' : 'Mobile number or password is wrong.';
  String get sessionLost => _ne
      ? 'सुरक्षाका कारण तपाईंको लगइन हटाइयो (एप फेरि इन्स्टल वा ब्याकअपबाट फर्काइएको हुन सक्छ)। कृपया फेरि लगइन गर्नुहोस्।'
      : 'For security your login was removed (the app may have been reinstalled or restored). Please log in again.';
  String get loggedOut => _ne ? 'लगआउट भयो।' : 'Logged out.';
  String loggedInAs(String name) => _ne ? '$name को रूपमा लगइन' : 'Logged in as $name';
  String welcome(String name) => _ne ? 'स्वागत छ, $name!' : 'Welcome, $name!';

  String problem(FieldProblem p) => switch (p) {
        FieldProblem.required => _ne ? 'यो भर्नुहोस्।' : 'Please fill this in.',
        FieldProblem.phoneInvalid =>
          _ne ? '९ बाट सुरु हुने १० अंकको मोबाइल नम्बर लेख्नुहोस्।' : 'Enter a 10-digit mobile number starting with 9.',
        FieldProblem.nameTooShort => _ne ? 'पूरा नाम लेख्नुहोस्।' : 'Please write your full name.',
        FieldProblem.passwordTooShort => _ne ? 'कम्तीमा ८ अक्षर चाहिन्छ।' : 'Use at least 8 characters.',
        FieldProblem.passwordAllDigits => _ne ? 'अंक मात्र होइन, अक्षर पनि राख्नुहोस्।' : 'Use letters too, not only digits.',
        FieldProblem.passwordLikePhone =>
          _ne ? 'पासवर्डमा मोबाइल नम्बर नराख्नुहोस्।' : 'Do not use your phone number in the password.',
        FieldProblem.passwordsDiffer => _ne ? 'दुवै पासवर्ड मिलेनन्।' : 'The two passwords do not match.',
      };
}
