import '../../core/language.dart';
import '../../core/server_address.dart';
import 'server_settings.dart';

/// Text for Settings > Advanced (server address) and the LAN demo label, in Nepali and English.
class ServerStrings {
  const ServerStrings(this.language);
  final AppLanguage language;

  bool get _ne => language == AppLanguage.ne;

  String get advanced => _ne ? 'उन्नत (Advanced)' : 'Advanced';
  String get serverAddress => _ne ? 'सर्भरको ठेगाना' : 'Server address';
  String inUse(String address) => _ne ? 'अहिले प्रयोगमा: $address' : 'In use now: $address';
  String get fieldHint => 'http://192.168.x.x';
  String get scanQr => _ne ? 'QR कोड स्क्यान गर्नुहोस्' : 'Scan QR code';
  String get testConnection => _ne ? 'जडान जाँच गर्नुहोस्' : 'Test connection';
  String get testing => _ne ? 'जाँच गर्दै…' : 'Testing…';
  String get useAddress => _ne ? 'यो ठेगाना प्रयोग गर्नुहोस्' : 'Use this address';
  String get useDefault => _ne ? 'पूर्वनिर्धारित ठेगानामा फर्कनुहोस्' : 'Back to the default address';
  String saved(String address) => _ne
      ? 'अब $address प्रयोग हुन्छ। माथि आफ्नो वडा छान्नुहोस्।'
      : 'Now using $address. Choose your ward above.';
  String get connectedTapUse => _ne
      ? 'जडान भयो। एपलाई यो सर्भरमा लैजान "यो ठेगाना प्रयोग गर्नुहोस्" थिच्नुहोस्।'
      : 'Connected. Tap "Use this address" to switch the app to this server.';
  String get alreadyInUse =>
      _ne ? 'जडान भयो। यो सर्भर पहिल्यै प्रयोगमा छ।' : 'Connected. This server is already in use.';
  String get loggedOutNote => _ne
      ? 'सर्भर फेरिँदा तपाईं लगआउट हुनुहुन्छ (लगइन पुरानो सर्भरको हो)।'
      : 'Changing the server logs you out (the login belongs to the old server).';
  String get cannotLoadHint => _ne
      ? 'सर्भरमा जडान भएन? तल "उन्नत" मा सर्भरको ठेगाना राख्नुहोस्।'
      : 'Cannot reach the server? Set the server address under "Advanced" below.';

  String result(ConnectionResult r) => switch (r.outcome) {
        ConnectionOutcome.ok => _ne ? 'जडान भयो: CB-DEWS सर्भर ठीक छ।' : 'Connected: the CB-DEWS server is working.',
        ConnectionOutcome.invalidAddress => problem(r.problem!),
        ConnectionOutcome.unreachable => _ne
            ? 'सर्भरसम्म पुग्न सकिएन। ठेगाना, ल्यापटपको फायरवाल र फोन उही Wi-Fi मा छ कि जाँच गर्नुहोस्।'
            : 'Cannot reach the server. Check the address, the laptop\'s firewall, and that the phone is on the same Wi-Fi.',
        ConnectionOutcome.notCbDews => _ne
            ? 'त्यहाँ केही छ, तर CB-DEWS सर्भर होइन।'
            : 'Something answered, but it is not a CB-DEWS server.',
        ConnectionOutcome.serverProblem => _ne
            ? 'CB-DEWS सर्भरमा समस्या छ (कोड ${r.statusCode})।'
            : 'The CB-DEWS server has a problem (code ${r.statusCode}).',
      };

  String problem(AddressProblem p) => switch (p) {
        AddressProblem.empty => _ne ? 'ठेगाना लेख्नुहोस्।' : 'Enter an address.',
        AddressProblem.invalid => _ne ? 'यो ठेगाना मिलेन।' : 'This is not a valid address.',
        AddressProblem.unsupportedScheme =>
          _ne ? 'http:// वा https:// ठेगाना मात्र।' : 'Only http:// or https:// addresses.',
        AddressProblem.hasPath => _ne
            ? 'ठेगाना मात्र लेख्नुहोस्, जस्तै http://192.168.1.95 (/api बिना)।'
            : 'Enter only the address, e.g. http://192.168.1.95 (without /api).',
        AddressProblem.httpsRequired =>
          _ne ? 'यो एपले https:// ठेगाना मात्र प्रयोग गर्छ।' : 'This app only uses https:// addresses.',
        AddressProblem.httpOnlyOnLocalNetwork => _ne
            ? 'http:// स्थानीय नेटवर्कको ठेगाना (जस्तै 192.168.x.x) मा मात्र। इन्टरनेटको सर्भरलाई https:// चाहिन्छ।'
            : 'http:// only to a local network address (e.g. 192.168.x.x). Internet servers need https://.',
      };

  // QR scanner
  String get scanTitle => _ne ? 'सर्भरको QR कोड स्क्यान' : 'Scan the server QR code';
  String get scanHelp => _ne
      ? 'ल्यापटपमा देखाइएको QR कोडतर्फ क्यामेरा फर्काउनुहोस्।'
      : 'Point the camera at the QR code shown on the laptop.';
  String get cameraError => _ne
      ? 'क्यामेरा खोल्न सकिएन। फोनको सेटिङमा क्यामेराको अनुमति दिनुहोस्, वा ठेगाना आफैं लेख्नुहोस्।'
      : 'The camera could not be opened. Allow camera access in the phone settings, or type the address.';

  // LAN demo build label
  String get lanDemoTitle => _ne ? 'LAN डेमो बिल्ड' : 'LAN demo build';
  String get lanDemoBody => _ne
      ? 'ल्यापटप-Wi-Fi प्रदर्शनका लागि मात्र। स्थानीय नेटवर्कमा सादा http:// प्रयोग गर्न सक्छ। वास्तविक प्रयोगका लागि होइन।'
      : 'For the laptop-over-Wi-Fi demonstration only. May use plain http:// on a local network. Not for real use.';
}
