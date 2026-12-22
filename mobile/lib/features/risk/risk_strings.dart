import '../../core/language.dart';
import '../../core/nepal_time.dart';
import '../alerts/alert_labels.dart';
import '../alerts/models/alert.dart' show Severity;

/// Texts of the risk card, in Nepali and English (decision D7). Level and hazard words
/// are the same as on alerts (alert_labels.dart).
class RiskStrings {
  const RiskStrings(this.language);
  final AppLanguage language;

  bool get _ne => language == AppLanguage.ne;

  String get title => _ne ? 'वर्षाका आधारमा अहिलेको जोखिम' : 'Risk from rainfall now';
  String get loading => _ne ? 'अहिलेको जोखिम लोड हुँदै…' : 'Loading the current risk…';
  String get notAvailable => _ne
      ? 'अहिलेको जोखिम थाहा छैन: अझै डाउनलोड भएको छैन। एक पटक इन्टरनेटमा जोडिनुहोस्। यसको अर्थ सुरक्षित भन्ने होइन।'
      : 'Current risk not known: not downloaded yet. Connect to the internet once. This does not mean it is safe.';
  String weatherUpdated(DateTime t) => _ne
      ? 'मौसम तथ्याङ्क अन्तिम पटक डाउनलोड: ${formatNepalTime(t, language)}'
      : 'Weather data last downloaded: ${formatNepalTime(t, language)}';
  String get noWeatherData =>
      _ne ? 'मौसम तथ्याङ्क अझै डाउनलोड भएको छैन।' : 'No weather data has been downloaded yet.';
  String lastKnown(Severity level, DateTime at) => _ne
      ? 'पछिल्लो थाहा भएको: ${severityLabel(level, language)} (${formatNepalTime(at, language)})'
      : 'Last known: ${severityLabel(level, language)} (${formatNepalTime(at, language)})';
  String get unknownMeaning => _ne
      ? 'अज्ञात = हालको तथ्याङ्क छैन। यसको अर्थ सुरक्षित भन्ने होइन: मौसमप्रति सचेत रहनुहोस् र अधिकारीहरूको निर्देशन पालना गर्नुहोस्।'
      : 'Unknown = no recent data. It does not mean it is safe: stay alert to the weather and follow the authorities.';
  String get note => _ne
      ? 'वर्षाको तथ्याङ्कबाट स्वचालित प्रोटोटाइप अनुमान। यो आधिकारिक चेतावनी होइन: जल तथा मौसम विज्ञान विभाग (DHM) र स्थानीय अधिकारीहरूको निर्देशन पालना गर्नुहोस्।'
      : 'Automatic prototype estimate from rainfall. Not an official warning: follow DHM and the local authorities.';
}
