import '../../core/language.dart';
import '../../core/nepal_time.dart';
import '../offline/offline_bundle.dart';

/// Texts of the Safety, Contacts and Centres screens and the SOS button, in Nepali and
/// English (decision D7).
class SafetyStrings {
  const SafetyStrings(this.language);
  final AppLanguage language;

  bool get _ne => language == AppLanguage.ne;
  String _n(Object v) => AppStrings(language).digits(v);

  // Tabs and titles
  String get tabAlerts => _ne ? 'चेतावनी' : 'Alerts';
  String get tabSafety => _ne ? 'सुरक्षा' : 'Safety';
  String get tabContacts => _ne ? 'सम्पर्क' : 'Contacts';
  String get tabCentres => _ne ? 'आश्रयस्थल' : 'Centres';
  String get safetyTitle => _ne ? 'सुरक्षा निर्देशिका' : 'Safety guidelines';
  String get contactsTitle => _ne ? 'आपतकालीन सम्पर्क' : 'Emergency contacts';
  String get centresTitle => _ne ? 'सुरक्षित आश्रयस्थल' : 'Evacuation centres';

  // Saved copy ("works offline")
  String savedOn(DateTime t) => _ne ? '${formatNepalTime(t, language)} मा सुरक्षित गरिएको' : 'Saved on ${formatNepalTime(t, language)}';
  String offlineSavedOn(DateTime t) => _ne
      ? 'इन्टरनेट छैन। ${formatNepalTime(t, language)} मा सुरक्षित गरिएको प्रति देखाइँदैछ।'
      : 'No connection. Showing the copy saved on ${formatNepalTime(t, language)}.';
  String notUpdatedSavedOn(DateTime t) => _ne
      ? 'अद्यावधिक हुन सकेन। ${formatNepalTime(t, language)} मा सुरक्षित गरिएको प्रति देखाइँदैछ।'
      : 'Could not update. Showing the copy saved on ${formatNepalTime(t, language)}.';
  String get builtIn => _ne
      ? 'एपभित्रै राखिएका आपतकालीन नम्बरहरू। नयाँ जानकारी लिन एक पटक इन्टरनेटमा जोडिनुहोस्।'
      : 'Emergency numbers built into the app. Connect to the internet once to get the latest information.';
  String get notDownloaded => _ne
      ? 'अझै डाउनलोड भएको छैन। एक पटक इन्टरनेटमा जोडिनुहोस्; त्यसपछि यो इन्टरनेटबिना पनि चल्छ।'
      : 'Not downloaded yet. Connect to the internet once; after that it works without a connection.';
  String get updating => _ne ? 'अद्यावधिक गर्दै…' : 'Updating…';
  String get pullToUpdate => _ne ? 'अद्यावधिक गर्न तल तान्नुहोस्' : 'Pull down to update';

  // Guidelines
  String hazard(GuidelineHazard h) => switch (h) {
        GuidelineHazard.flood => _ne ? 'बाढी' : 'Flood',
        GuidelineHazard.landslide => _ne ? 'पहिरो' : 'Landslide',
        GuidelineHazard.heavyRain => _ne ? 'भारी वर्षा' : 'Heavy rain',
        GuidelineHazard.general => _ne ? 'पूर्वतयारी' : 'Be prepared',
      };
  String phase(GuidelinePhase p) => switch (p) {
        GuidelinePhase.before => _ne ? 'घटनाअघि' : 'Before',
        GuidelinePhase.during => _ne ? 'घटनाको बेला' : 'During',
        GuidelinePhase.after => _ne ? 'घटनापछि' : 'After',
      };
  String get prototypeNote => _ne
      ? 'प्रोटोटाइप निर्देशन: यो अझै NDRRMA र नेपाल रेडक्रसका आधिकारिक सामग्रीसँग जाँच्न बाँकी छ। सधैं अधिकारीहरूको निर्देशन पालना गर्नुहोस्।'
      : 'Prototype guidance: still to be reviewed against official NDRRMA and Nepal Red Cross material. Always follow instructions from the authorities.';
  String get source => _ne ? 'स्रोत' : 'Source';
  String get noGuidelines => _ne ? 'कुनै सुरक्षा निर्देशन छैन।' : 'No safety guidelines yet.';

  // Contacts
  String call(String phone) => _ne ? '${_n(phone)} मा फोन' : 'Call $phone';
  String verifiedOn(DateTime date) => _ne
      ? '${_n(date.day)} ${_monthsNe[date.month - 1]} ${_n(date.year)} मा जाँच गरिएको'
      : 'Verified on ${date.day} ${_monthsEn[date.month - 1]} ${date.year}';
  String get nationalNumbers => _ne ? 'राष्ट्रिय नम्बरहरू (नेपालभर)' : 'National numbers (all of Nepal)';
  String wardNumbers(String ward) => _ne ? '$ward का नम्बरहरू' : 'Numbers for $ward';
  String get localLater => _ne
      ? 'पोखराका स्थानीय नम्बरहरू आधिकारिक स्रोतबाट जाँच गरेपछि थपिनेछन्।'
      : 'Local Pokhara numbers will be added after they have been checked with official sources.';
  String dialFailed(String phone) =>
      _ne ? 'फोन एप खुल्न सकेन। आफैं ${_n(phone)} डायल गर्नुहोस्।' : 'Could not open the phone app. Dial $phone yourself.';
  String get noContacts => _ne ? 'कुनै आपतकालीन नम्बर छैन।' : 'No emergency numbers yet.';

  /// The warning on the report screens. Uses the police number from the contacts data.
  String emergencyNote(EmergencyContact? police) {
    if (police == null) {
      return _ne
          ? 'जीवन खतरामा छ भने पहिले आपतकालीन सेवामा फोन गर्नुहोस्। यो सूचना आपतकालीन सेवा होइन।'
          : 'If lives are in danger, call the emergency services first. This report is not an emergency service.';
    }
    return _ne
        ? 'जीवन खतरामा छ भने पहिले ${_n(police.phone)} (${police.name(language)}) मा फोन गर्नुहोस्। यो सूचना आपतकालीन सेवा होइन।'
        : 'If lives are in danger, call ${police.phone} (${police.name(language)}) first. This report is not an emergency service.';
  }

  // SOS (personal safety only, decision D6)
  String get sos => 'SOS';
  String get sosTooltip => _ne ? 'आपतकालीन: फोन वा आफ्नो स्थान पठाउनुहोस्' : 'Emergency: call, or send your location';
  String get sosTitle => _ne ? 'आपतकालीन' : 'Emergency';
  String get sosIntro => _ne
      ? 'थिच्दा फोनको डायलर खुल्छ; त्यहाँ कल थिच्नुहोस्।'
      : 'Tapping opens your phone\'s dialer; press Call there.';
  String get shareLocation => _ne ? 'मेरो स्थान SMS मा पठाउनुहोस्' : 'Share my location by SMS';
  String get shareLocationHelp => _ne
      ? 'तपाईंको स्थान लेखिएको SMS खुल्छ; कसलाई पठाउने तपाईं आफैं छान्नुहुन्छ।'
      : 'Opens your SMS app with your location written in; you choose who to send it to.';
  String get sosPrivacy => _ne
      ? 'यी बटनले तपाईंको आफ्नै फोन प्रयोग गर्छन्। CB-DEWS ले केही पनि पाउँदैन वा अधिकारीलाई पठाउँदैन।'
      : 'These buttons use your own phone. Nothing is sent to CB-DEWS or to the authorities.';
  String get findingLocation => _ne ? 'स्थान खोज्दै…' : 'Finding your location…';
  String get smsFailed => _ne ? 'SMS एप खुल्न सकेन।' : 'Could not open the SMS app.';
  String get noSosNumbers => _ne
      ? 'आपतकालीन नम्बर उपलब्ध छैन। स्थानीय आपतकालीन नम्बरमा फोन गर्नुहोस्।'
      : 'No emergency numbers available. Call your local emergency number.';

  /// The SMS text. The map link and coordinates stay in ASCII digits so every phone and
  /// map app can read them.
  String smsBody({required double latitude, required double longitude, double? accuracyM, required DateTime at}) {
    final lat = latitude.toStringAsFixed(5);
    final lng = longitude.toStringAsFixed(5);
    final link = 'https://www.openstreetmap.org/?mlat=$lat&mlon=$lng#map=17/$lat/$lng';
    final t = at.toUtc().add(nepalOffset);
    final clock = '${_two(t.hour)}:${_two(t.minute)}';
    final accuracy = accuracyM == null ? '' : (_ne ? ', करिब ${_n(accuracyM.round())} मिटर शुद्धता' : ', accurate to about ${accuracyM.round()} m');
    return _ne
        ? 'मलाई सहयोग चाहिन्छ। मेरो स्थान (${_n(clock)} बजे$accuracy): $lat, $lng $link'
        : 'I need help. My location (at $clock NPT$accuracy): $lat, $lng $link';
  }

  // Centres
  String get nearestFirst => _ne
      ? 'नजिकको पहिले (तपाईंको स्थान यही फोनमा मात्र रहन्छ)'
      : 'Nearest first (your location stays on this phone)';
  String get sortByDistance => _ne ? 'दूरीअनुसार मिलाउनुहोस्' : 'Sort by distance';
  String capacity(int people) => _ne ? '${_n(people)} जना अट्ने' : 'Room for $people people';
  String distance(double metres) => metres < 1000
      ? (_ne ? '${_n(metres.round())} मि.' : '${metres.round()} m')
      : (_ne ? '${_n((metres / 1000).toStringAsFixed(1))} कि.मि.' : '${(metres / 1000).toStringAsFixed(1)} km');
  String get yourWard => _ne ? 'तपाईंको वडा' : 'Your ward';
  String get facilities => _ne ? 'सुविधा' : 'Facilities';
  String get callCentre => _ne ? 'केन्द्रमा फोन गर्नुहोस्' : 'Call the centre';
  String get mapNeedsInternet => _ne
      ? 'नक्साको पृष्ठभूमिका लागि इन्टरनेट चाहिन्छ। आश्रयस्थल, वडा र सूची इन्टरनेटबिना पनि चल्छन्।'
      : 'Map background needs internet. Centres, wards and the list work offline.';
  String get noCentres => _ne ? 'अहिलेसम्म पुष्टि गरिएको कुनै आश्रयस्थल छैन।' : 'No verified evacuation centres yet.';
  String noCentresInWard(String ward) =>
      _ne ? '$ward: अहिलेसम्म पुष्टि गरिएको आश्रयस्थल छैन।' : '$ward: no verified evacuation centres yet.';
  String centreVerifiedBy(String source, DateTime? date) {
    final when = date == null ? '' : ', ${verifiedOn(date)}';
    return _ne ? 'पुष्टि गर्ने: $source$when' : 'Checked by $source$when';
  }
  String boundarySource(String source, String licence) => _ne
      ? 'वडा सीमा: $source ($licence)। खुला तथ्याङ्क, आधिकारिक नापी सीमा होइन।'
      : 'Ward boundaries: $source ($licence). Open data, not an official survey boundary.';
  String get demo => _ne ? 'डेमो (वास्तविक होइन)' : 'DEMO (not real)';

  static String _two(int v) => v.toString().padLeft(2, '0');
  static const _monthsEn = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  static const _monthsNe = [
    'जनवरी', 'फेब्रुअरी', 'मार्च', 'अप्रिल', 'मे', 'जुन',
    'जुलाई', 'अगस्ट', 'सेप्टेम्बर', 'अक्टोबर', 'नोभेम्बर', 'डिसेम्बर',
  ];
}
