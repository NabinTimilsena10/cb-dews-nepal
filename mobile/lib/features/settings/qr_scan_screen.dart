import 'package:material_ui/material_ui.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

import '../../core/language.dart';
import 'server_strings.dart';

/// Opens the camera, reads ONE QR code and returns its text (e.g. "http://192.168.1.95"),
/// or null if the user goes back. The text is checked afterwards like a typed address.
/// The camera picture is never saved or sent anywhere.
Future<String?> scanServerQr(BuildContext context, AppLanguage language) =>
    Navigator.of(context).push<String>(MaterialPageRoute(builder: (_) => QrScanScreen(language: language)));

class QrScanScreen extends StatefulWidget {
  const QrScanScreen({super.key, required this.language});
  final AppLanguage language;

  @override
  State<QrScanScreen> createState() => _QrScanScreenState();
}

class _QrScanScreenState extends State<QrScanScreen> {
  // Only QR codes; Android asks for the camera permission when it starts.
  final _controller = MobileScannerController(
    formats: const [BarcodeFormat.qrCode],
    detectionSpeed: DetectionSpeed.noDuplicates,
  );
  bool _done = false;

  void _onDetect(BarcodeCapture capture) {
    if (_done) return;
    for (final code in capture.barcodes) {
      final text = code.rawValue;
      if (text != null && text.trim().isNotEmpty) {
        _done = true;
        Navigator.of(context).pop(text.trim());
        return;
      }
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final s = ServerStrings(widget.language);
    return Scaffold(
      appBar: AppBar(title: Text(s.scanTitle)),
      body: Column(
        children: [
          Expanded(
            child: MobileScanner(
              controller: _controller,
              onDetect: _onDetect,
              errorBuilder: (context, error) => Center(
                child: Padding(padding: const EdgeInsets.all(24), child: Text(s.cameraError)),
              ),
            ),
          ),
          Padding(padding: const EdgeInsets.all(16), child: Text(s.scanHelp, textAlign: TextAlign.center)),
        ],
      ),
    );
  }
}
