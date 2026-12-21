import 'errors.dart';

/// The two languages the app supports (decision D7).
enum AppLanguage { ne, en }

/// General app text in Nepali and English.
/// Alert-specific words (severity, hazard, source) live in features/alerts/alert_labels.dart.
class AppStrings {
  const AppStrings(this.language);
  final AppLanguage language;

  bool get _ne => language == AppLanguage.ne;

  String get appName => 'CB-DEWS Nepal';
  String get activeAlerts => _ne ? 'सक्रिय चेतावनीहरू' : 'Active alerts';
  String get noActiveAlerts => _ne ? 'हाल कुनै सक्रिय चेतावनी छैन' : 'No active alerts';
  String get noActiveAlertsForMyWards => _ne
      ? 'तपाईंका वडाहरूमा हाल कुनै सक्रिय चेतावनी छैन'
      : 'No active alerts for your wards';
  String get myWards => _ne ? 'मेरा वडा' : 'My wards';
  String get allWards => _ne ? 'सबै वडा' : 'All wards';
  String get pullToRefresh =>
      _ne ? 'ताजा गर्न तल तान्नुहोस्' : 'Pull down to refresh';
  String get retry => _ne ? 'फेरि प्रयास गर्नुहोस्' : 'Try again';
  String get whatToDo => _ne ? 'के गर्ने' : 'What to do';
  String get wards => _ne ? 'वडा' : 'Wards';
  String get expires => _ne ? 'म्याद सकिने' : 'Expires';
  String get source => _ne ? 'स्रोत' : 'Source';
  String get switchLanguage => _ne ? 'English' : 'नेपाली';
  String get switchLanguageTooltip =>
      _ne ? 'Switch to English' : 'नेपालीमा हेर्नुहोस्';
  String get disclaimer => _ne
      ? 'यो प्रणाली जल तथा मौसम विज्ञान विभाग (DHM), BIPAD र आधिकारिक निकायहरूको पूरक हो। सधैं आधिकारिक निर्देशन पालना गर्नुहोस्।'
      : 'This app complements DHM, BIPAD and official authorities. Always follow official instructions.';

  // Setup / settings
  String get setupTitle => _ne ? 'सुरुवाती सेटअप' : 'Setup';
  String get settings => _ne ? 'सेटिङ' : 'Settings';
  String get chooseLanguage => _ne ? 'भाषा' : 'Language';
  String get chooseWards =>
      _ne ? 'कुन वडाको चेतावनी पाउन चाहनुहुन्छ?' : 'Which wards do you want alerts for?';
  String get demoWard => _ne ? 'डेमो (वास्तविक होइन)' : 'DEMO (not real)';
  String get save => _ne ? 'सुरक्षित गर्नुहोस्' : 'Save';
  String get pickAWard => _ne ? 'कम्तीमा एउटा वडा छान्नुहोस्।' : 'Choose at least one ward.';
  String get wardsChanged => _ne
      ? 'तपाईंले पहिले छानेको वडा अब सूचीमा छैन (परीक्षण वडा हटाइएका छन्)। कृपया आफ्नो वडा फेरि छान्नुहोस्।'
      : 'A ward you chose before is no longer offered (the test wards were removed). Please choose your ward again.';
  String boundarySource(String source, String licence) => _ne
      ? 'वडा सीमा: $source ($licence)। खुला तथ्याङ्क, आधिकारिक नापी सीमा होइन।'
      : 'Ward boundaries: $source ($licence). Open data, not an official survey boundary.';
  String get privacyNote => _ne
      ? 'हामी तपाईंले छानेका वडा मात्र राख्छौं, तपाईंको स्थान (GPS) होइन।'
      : 'We keep only the wards you choose, never your location (GPS).';

  // Notification permission
  String get permissionTitle => _ne ? 'सूचना अनुमति' : 'Notifications';
  String get permissionReason => _ne
      ? 'एप बन्द हुँदा पनि तपाईंको वडामा बाढी वा पहिरोको चेतावनी तुरुन्तै देखाउन हामीलाई सूचनाको अनुमति चाहिन्छ।'
      : 'We need permission to show notifications so flood and landslide warnings for your wards reach you at once, even when the app is closed.';
  String get continueLabel => _ne ? 'जारी राख्नुहोस्' : 'Continue';
  String get permissionDenied => _ne
      ? 'सूचना बन्द छ। फोनको सेटिङबाट CB-DEWS को सूचना खोल्न सकिन्छ।'
      : 'Notifications are off. You can turn them on for CB-DEWS in the phone settings.';

  // Alert detail
  String get alertDetail => _ne ? 'चेतावनी' : 'Alert';
  String get alertNotAvailable => _ne
      ? 'यो चेतावनी अब उपलब्ध छैन (रद्द गरिएको हुन सक्छ)।'
      : 'This alert is no longer available (it may have been cancelled).';
  String get alertExpired => _ne ? 'यो चेतावनीको म्याद सकिएको छ।' : 'This alert has expired.';

  String wardFallback(int id) => _ne ? 'वडा #${digits(id)}' : 'Ward #$id';

  String errorMessage(AppException error) => switch (error) {
        NetworkException() => _ne
            ? 'सर्भरमा जडान हुन सकेन। इन्टरनेट जाँच गरी फेरि प्रयास गर्नुहोस्।'
            : 'Cannot reach server. Check your connection and try again.',
        ServerException(:final statusCode) => _ne
            ? 'सर्भरमा समस्या आयो (कोड ${digits(statusCode)})।'
            : 'The server had a problem (code $statusCode).',
        DataFormatException() => _ne
            ? 'सर्भरबाट अनपेक्षित डाटा आयो।'
            : 'The server sent data the app did not understand.',
        // The server's own reasons are in English; screens show them under the right field
        // where they can, with a translated hint first.
        ValidationException(:final allMessages) => _ne
            ? 'सर्भरले स्वीकार गरेन। कृपया जाँच गर्नुहोस्: ${allMessages.join(' ')}'
            : 'The server did not accept this. Please check: ${allMessages.join(' ')}',
        RateLimitedException(:final retryAfter) => retryAfter == null
            ? (_ne ? 'धेरै पटक प्रयास भयो। केही बेरपछि फेरि प्रयास गर्नुहोस्।' : 'Too many attempts. Please try again later.')
            : (_ne
                ? 'धेरै पटक प्रयास भयो। ${digits(_minutes(retryAfter))} मिनेटपछि फेरि प्रयास गर्नुहोस्।'
                : 'Too many attempts. Please try again in ${_minutes(retryAfter)} minutes.'),
        UnauthorizedException(isStaffAccount: true) => _ne
            ? 'कर्मचारी खाताबाट एपमा लगइन गर्न मिल्दैन। कृपया अधिकारी ड्यासबोर्ड प्रयोग गर्नुहोस्। प्रकोपको सूचना दिन छुट्टै नागरिक खाता खोल्नुहोस्।'
            : 'Staff accounts cannot log in to the app. Please use the authority dashboard. To report hazards, register a separate citizen account.',
        UnauthorizedException() => _ne
            ? 'तपाईंको लगइन सकियो। कृपया फेरि लगइन गर्नुहोस्।'
            : 'Your login has ended. Please log in again.',
      };

  /// Whole minutes, rounded up, at least 1.
  static int _minutes(Duration d) => (d.inSeconds / 60).ceil().clamp(1, 1 << 30);

  /// Shows numbers with Devanagari digits (०१२…) in Nepali, normal digits in English.
  String digits(Object value) {
    final text = value.toString();
    if (!_ne) return text;
    const nepaliDigits = '०१२३४५६७८९';
    return text.replaceAllMapped(
      RegExp('[0-9]'),
      (m) => nepaliDigits[int.parse(m[0]!)],
    );
  }
}
