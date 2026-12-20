import 'package:url_launcher/url_launcher.dart';

/// Hands things over to the phone's own apps. The app never calls or texts by itself:
/// the dialer or SMS app opens, filled in, and the user presses Call or Send there.
/// Nothing goes through our server (decision D6).
abstract class PhoneActions {
  /// Open the dialer with [phone] typed in. False if no app could open it.
  Future<bool> dial(String phone);

  /// Open the SMS app with [body] written; the user picks who to send it to.
  Future<bool> composeSms(String body);

  /// Open a web page (e.g. the source of an emergency number) in the browser.
  Future<bool> openLink(String url);
}

/// tel: link for [phone], keeping only digits and a leading + ("061-123 456" -> tel:061123456).
Uri telUri(String phone) => Uri(scheme: 'tel', path: phone.replaceAll(RegExp(r'[^\d+]'), ''));

/// sms: link with no recipient. The body is %-encoded by hand: Uri's queryParameters would
/// turn spaces into "+", which some SMS apps show as "+".
Uri smsUri(String body) => Uri.parse('sms:?body=${Uri.encodeComponent(body)}');

class UrlLauncherPhoneActions implements PhoneActions {
  @override
  Future<bool> dial(String phone) => _open(telUri(phone));

  @override
  Future<bool> composeSms(String body) => _open(smsUri(body));

  @override
  Future<bool> openLink(String url) => _open(Uri.parse(url), LaunchMode.externalApplication);

  Future<bool> _open(Uri uri, [LaunchMode mode = LaunchMode.platformDefault]) async {
    try {
      return await launchUrl(uri, mode: mode);
    } on Object {
      return false; // e.g. a tablet without a phone app
    }
  }
}
