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
      };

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
