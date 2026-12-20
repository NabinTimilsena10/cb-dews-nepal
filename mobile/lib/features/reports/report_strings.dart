import 'package:material_ui/material_ui.dart';

import '../../core/language.dart';
import 'device_inputs.dart';
import 'outbox.dart';
import 'report_draft.dart';
import 'report_models.dart';

/// Report words in Nepali and English (decision D7).
class ReportStrings {
  const ReportStrings(this.language);
  final AppLanguage language;

  bool get _ne => language == AppLanguage.ne;
  String _n(Object v) => AppStrings(language).digits(v);

  String get reportHazard => _ne ? 'जोखिमको सूचना दिनुहोस्' : 'Report a hazard';
  String get myReports => _ne ? 'मेरा सूचनाहरू' : 'My reports';
  String get next => _ne ? 'अर्को' : 'Next';
  String get back => _ne ? 'पछाडि' : 'Back';
  String get send => _ne ? 'पठाउनुहोस्' : 'Send report';
  String get cancel => _ne ? 'रद्द' : 'Cancel';

  // Steps
  String get stepHazard => _ne ? 'के देख्नुभयो?' : 'What did you see?';
  String get stepDescription => _ne ? 'छोटो विवरण' : 'Short description';
  String get stepLocation => _ne ? 'स्थान' : 'Location';
  String get stepPhotos => _ne ? 'फोटो (ऐच्छिक)' : 'Photos (optional)';
  String get stepReview => _ne ? 'जाँचेर पठाउनुहोस्' : 'Check and send';
  String get chooseHazard => _ne ? 'एउटा छान्नुहोस्।' : 'Choose one.';
  String get emergencyNote => _ne
      ? 'जीवन खतरामा छ भने पहिले १०० (नेपाल प्रहरी) मा फोन गर्नुहोस्। यो सूचना आपतकालीन सेवा होइन।'
      : 'If lives are in danger, call 100 (Nepal Police) first. This report is not an emergency service.';

  String hazard(ReportHazard h) => switch (h) {
        ReportHazard.flood => _ne ? 'बाढी' : 'Flood',
        ReportHazard.landslide => _ne ? 'पहिरो' : 'Landslide',
        ReportHazard.heavyRain => _ne ? 'भारी वर्षा' : 'Heavy rain',
        ReportHazard.roadBlocked => _ne ? 'सडक अवरुद्ध' : 'Road blocked',
        ReportHazard.other => _ne ? 'अन्य' : 'Other',
      };

  static IconData hazardIcon(ReportHazard h) => switch (h) {
        ReportHazard.flood => Icons.flood,
        ReportHazard.landslide => Icons.landslide,
        ReportHazard.heavyRain => Icons.thunderstorm,
        ReportHazard.roadBlocked => Icons.remove_road,
        ReportHazard.other => Icons.report_outlined,
      };

  // Description
  String get descriptionLabel => _ne ? 'के भइरहेको छ?' : 'What is happening?';
  String get descriptionHint => _ne
      ? 'जस्तै: खोलाको पानी पुलमाथि आयो, बाटो बन्द छ।'
      : 'For example: the river is over the bridge, the road is closed.';
  String descriptionProblem(DescriptionProblem p) => switch (p) {
        DescriptionProblem.tooShort => _ne
            ? 'कम्तीमा ${_n(minDescriptionLength)} अक्षर लेख्नुहोस्।'
            : 'Please write at least $minDescriptionLength characters.',
        DescriptionProblem.tooLong => _ne
            ? 'बढीमा ${_n(maxDescriptionLength)} अक्षर।'
            : 'At most $maxDescriptionLength characters.',
      };

  // Location
  String get locationReason => _ne
      ? 'अधिकारीले जोखिम कहाँ छ भनेर थाहा पाउन यो सूचनाको लागि मात्र तपाईंको स्थान लिइन्छ; एप बन्द हुँदा कहिल्यै होइन।'
      : 'Your location is taken only for this report, so the authority knows where the hazard is; never when the app is closed.';
  String get useMyLocation => _ne ? 'मेरो स्थान प्रयोग गर्नुहोस्' : 'Use my location';
  String get findingLocation => _ne ? 'स्थान खोज्दै…' : 'Finding your location…';
  String get updateLocation => _ne ? 'फेरि GPS लिनुहोस्' : 'Get GPS again';
  String get backToGps => _ne ? 'GPS बिन्दुमा फर्काउनुहोस्' : 'Back to GPS point';
  String accuracy(double m) => _ne ? 'GPS शुद्धता: करिब ${_n(m.round())} मिटर' : 'GPS accuracy: about ${m.round()} m';
  String get accuracyUnknown => _ne ? 'GPS शुद्धता थाहा छैन' : 'GPS accuracy unknown';
  String get accuracyPoor => _ne
      ? 'शुद्धता कम छ। खुला ठाउँमा गएर फेरि GPS लिनुहोस्, वा नक्सा सारेर पिन मिलाउनुहोस्।'
      : 'Accuracy is low. Go to an open place and get GPS again, or move the map to place the pin.';
  String get dragHint => _ne
      ? 'पिन ठीक ठाउँमा छैन भने नक्सा सार्नुहोस्; पिन बीचमै रहन्छ।'
      : 'If the pin is in the wrong place, move the map; the pin stays in the middle.';
  String get pinMoved => _ne ? 'तपाईंले पिन सार्नुभयो।' : 'You moved the pin.';
  String ward(String name) => _ne ? 'वडा: $name' : 'Ward: $name';
  String get wardChecking => _ne ? 'वडा पत्ता लगाउँदै…' : 'Checking the ward…';
  String get wardUnknown => _ne
      ? 'अहिले वडा पत्ता लागेन (इन्टरनेट छैन?)। सूचना पठाउँदा सर्भरले पत्ता लगाउँछ।'
      : 'Could not check the ward now (offline?). The server works it out when the report arrives.';
  String get outsidePilot => _ne
      ? 'यो स्थान परीक्षण गरिएका दुई वडाभन्दा बाहिर छ। तपाईं पठाउन सक्नुहुन्छ, तर यहाँबाट चेतावनी जारी नहुन सक्छ।'
      : 'This place is outside the two pilot wards. You can still send it, but no alert may be issued from it.';
  String get mapAttribution => '© OpenStreetMap';
  String locationProblem(LocationProblem p) => switch (p) {
        LocationProblem.serviceOff => _ne ? 'फोनको लोकेसन (GPS) बन्द छ।' : 'Location (GPS) is switched off on the phone.',
        LocationProblem.denied => _ne
            ? 'स्थानको अनुमति दिइएन। यस बिना सूचना पठाउन मिल्दैन।'
            : 'Location permission was not given. A report needs a location.',
        LocationProblem.deniedForever => _ne
            ? 'स्थानको अनुमति बन्द छ। फोनको सेटिङमा CB-DEWS को "Location" खोल्नुहोस्।'
            : 'Location permission is off. Turn on "Location" for CB-DEWS in the phone settings.',
        LocationProblem.timeout =>
          _ne ? 'GPS भेटिएन। खुला ठाउँमा गएर फेरि प्रयास गर्नुहोस्।' : 'No GPS signal. Try again in an open place.',
      };
  String get openSettings => _ne ? 'सेटिङ खोल्नुहोस्' : 'Open settings';
  String get needLocation => _ne ? 'पहिले स्थान लिनुहोस्।' : 'Please get the location first.';

  // Photos
  String get photosPrivacy => _ne
      ? 'फोटो अधिकारीले मात्र हेर्न सक्छन्; फोटोभित्रको स्थान (GPS) र क्यामेराको जानकारी हटाइन्छ।'
      : 'Photos are only seen by authorities; the location data inside photos is removed.';
  String get camera => _ne ? 'क्यामेरा' : 'Camera';
  String get gallery => _ne ? 'ग्यालरी' : 'Gallery';
  String photoCount(int n) => _ne ? '${_n(n)}/${_n(maxPhotos)} फोटो' : '$n/$maxPhotos photos';
  String get photoLimit => _ne ? 'बढीमा ${_n(maxPhotos)} फोटो।' : 'At most $maxPhotos photos.';
  String get preparingPhoto => _ne ? 'फोटो सानो बनाउँदै…' : 'Making the photo smaller…';
  String get photoFailed => _ne ? 'यो फोटो पढ्न सकिएन। अर्को छान्नुहोस्।' : 'This photo could not be read. Please choose another.';
  String get removePhoto => _ne ? 'फोटो हटाउनुहोस्' : 'Remove photo';
  String photoSize(String original, String now) => _ne ? '$original → $now' : '$original → $now';
  String totalUpload(String size) => _ne ? 'पठाउने जम्मा: $size' : 'Total to send: $size';

  // Review and sending
  String get noPhotos => _ne ? 'फोटो छैन' : 'No photos';
  String get outsidePilotShort => _ne ? 'परीक्षण वडाभन्दा बाहिर' : 'Outside the pilot wards';
  String get sending => _ne ? 'पठाउँदै…' : 'Sending…';
  String get sentOk => _ne
      ? 'सूचना पठाइयो। अधिकारीले जाँच गरेपछि तपाईंलाई जानकारी दिइनेछ।'
      : 'Report sent. You will be told when the authority has checked it.';
  String get savedOffline => _ne
      ? 'अहिले पठाउन सकिएन। सूचना फोनमा सुरक्षित छ र इन्टरनेट आएपछि आफैं पठाइनेछ।'
      : 'Could not send now. The report is saved on the phone and will be sent automatically when you are back online.';
  String get leaveTitle => _ne ? 'सूचना छोड्ने?' : 'Discard this report?';
  String get leaveText => _ne ? 'लेखेको कुरा हराउनेछ।' : 'What you entered will be lost.';
  String get discard => _ne ? 'छोड्नुहोस्' : 'Discard';
  String get keepEditing => _ne ? 'जारी राख्नुहोस्' : 'Keep editing';
  String get demoReport => _ne ? 'डेमो सूचना (वास्तविक होइन)' : 'DEMO report (not real)';

  // Outbox
  String get waitingToSend => _ne ? 'पठाउन बाँकी' : 'Waiting to send';
  String get needsAttention => _ne ? 'सर्भरले स्वीकार गरेन' : 'Not accepted by the server';
  String get retryNow => _ne ? 'अहिले पठाउनुहोस्' : 'Send now';
  String get delete => _ne ? 'मेटाउनुहोस्' : 'Delete';
  String logoutWithWaiting(int n) => _ne
      ? '${_n(n)} वटा सूचना अझै पठाउन बाँकी छन्। तिनलाई फोनमै राखेर तपाईं यही खाताबाट फेरि लगइन गरेपछि पठाउने, कि मेटाउने? ती अर्को खाताबाट कहिल्यै पठाइँदैनन्।'
      : '$n report(s) are still waiting to be sent. Keep them on the phone and send them when you log in to this account again, or delete them? They are never sent from another account.';
  String get keepForLater => _ne ? 'राख्ने, पछि पठाउने' : 'Keep, send later';
  String get deleteThem => _ne ? 'मेटाउने' : 'Delete them';
  String get deleteTitle => _ne ? 'यो सूचना नपठाई मेटाउने?' : 'Delete this report without sending it?';
  String attempts(int n) => _ne ? '${_n(n)} पटक प्रयास' : '$n attempts';
  String outboxProblem(OutboxEntry e) => switch (e.problem) {
        null => _ne ? 'पठाउँदै…' : 'Sending…',
        OutboxProblem.network => _ne
            ? 'इन्टरनेट छैन वा कमजोर छ। जडान आएपछि आफैं पठाइनेछ।'
            : 'No or weak internet. It will be sent automatically when you are back online.',
        OutboxProblem.server => _ne
            ? 'सर्भरमा समस्या। केही बेरमा आफैं फेरि प्रयास हुनेछ।'
            : 'The server had a problem. It will be tried again automatically soon.',
        OutboxProblem.rateLimited => _ne
            ? 'एक घण्टामा धेरै सूचना पठाइयो (बढीमा ५)। पछि आफैं पठाइनेछ।'
            : 'Too many reports in one hour (at most 5). It will be sent automatically later.',
        OutboxProblem.needsLogin => _ne ? 'पठाउन फेरि लगइन गर्नुहोस्।' : 'Log in again to send it.',
        OutboxProblem.rejected => (_ne ? 'सर्भरले स्वीकार गरेन: ' : 'The server did not accept it: ') +
            e.serverMessages.join(' '),
      };

  // My reports
  String get noReports => _ne ? 'तपाईंले अहिलेसम्म कुनै सूचना पठाउनुभएको छैन।' : 'You have not sent any reports yet.';
  String get messageFromAuthority => _ne ? 'अधिकारीको सन्देश' : 'Message from the authority';
  String reportNumber(int id) => _ne ? 'सूचना #${_n(id)}' : 'Report #$id';
  String get loginToSee => _ne ? 'आफ्ना सूचना हेर्न लगइन गर्नुहोस्।' : 'Log in to see your reports.';
  String get description => _ne ? 'विवरण' : 'Description';
  String get photos => _ne ? 'फोटो' : 'Photos';
  String get coordinates => _ne ? 'निर्देशाङ्क' : 'Coordinates';
  String get sentAt => _ne ? 'पठाएको' : 'Sent';
  String get decidedAt => _ne ? 'जाँच गरेको' : 'Checked';

  String status(ReportStatus s) => switch (s) {
        ReportStatus.submitted => _ne ? 'पठाइएको' : 'Submitted',
        ReportStatus.underReview => _ne ? 'जाँच हुँदैछ' : 'Under review',
        ReportStatus.verified => _ne ? 'पुष्टि भयो' : 'Verified',
        ReportStatus.rejected => _ne ? 'अस्वीकृत' : 'Rejected',
        ReportStatus.duplicate => _ne ? 'दोहोरो' : 'Duplicate',
        ReportStatus.unknown => _ne ? 'अज्ञात' : 'Unknown',
      };

  String statusExplained(ReportStatus s) => switch (s) {
        ReportStatus.submitted =>
          _ne ? 'पुगेको छ। अधिकारीले अझै हेर्नुभएको छैन।' : 'Received. The authority has not looked at it yet.',
        ReportStatus.underReview => _ne ? 'अधिकारीले जाँच गर्दै हुनुहुन्छ।' : 'The authority is checking it.',
        ReportStatus.verified => _ne
            ? 'अधिकारीले जाँचेर पुष्टि गर्नुभयो। सार्वजनिक नक्सामा देखाइन्छ (तपाईंको नाम र फोटो बिना)।'
            : 'Checked and confirmed by the authority. Shown on the public map (without your name or photos).',
        ReportStatus.rejected =>
          _ne ? 'अधिकारीले जाँच गर्नुभयो तर पुष्टि गर्न सकेनन्।' : 'The authority checked it but could not confirm it.',
        ReportStatus.duplicate => _ne
            ? 'यही घटनाको सूचना पहिले नै आइसकेको थियो। धन्यवाद।'
            : 'The same event had already been reported. Thank you.',
        ReportStatus.unknown => '',
      };
}
