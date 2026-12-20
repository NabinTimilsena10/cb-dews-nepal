import 'package:material_ui/material_ui.dart';

import '../../core/language.dart';
import 'qr_scan_screen.dart';
import 'server_settings.dart';
import 'server_strings.dart';

/// Reads a QR code and returns its text (null = cancelled). Tests pass a fake.
typedef QrScanner = Future<String?> Function(BuildContext context, AppLanguage language);

/// Settings > Advanced: the server address. Closed by default: normal users never need it.
///
///   [ http://192.168.1.95 ]
///   (Scan QR code) (Test connection)
///   ┌ Connected. Tap "Use this address" to switch the app to this server. ┐
///   └ [Use this address]                                                    ┘
///
/// Scanning fills in the address and tests it at once. "Use this address" appears only
/// after a successful test of exactly the address in the field, so the one next step is
/// obvious and the app never switches to a server that did not answer. It switches the
/// whole app (and logs out, see ServerSettings.beforeChange). [onChanged] runs after a
/// switch, e.g. so the setup screen loads the wards from the new server.
class ServerAddressSection extends StatefulWidget {
  const ServerAddressSection({
    super.key,
    required this.server,
    required this.language,
    this.onChanged,
    this.scanner = scanServerQr,
  });

  final ServerSettings server;
  final AppLanguage language;
  final VoidCallback? onChanged;
  final QrScanner scanner;

  @override
  State<ServerAddressSection> createState() => _ServerAddressSectionState();
}

class _ServerAddressSectionState extends State<ServerAddressSection> {
  late final _field = TextEditingController(text: widget.server.current);
  bool _busy = false;
  String? _message;
  bool _messageIsError = false;

  /// The address (cleaned up) that the last test found working, or null.
  String? _working;

  ServerStrings get _s => ServerStrings(widget.language);

  @override
  void initState() {
    super.initState();
    _field.addListener(_fieldChanged);
  }

  @override
  void dispose() {
    _field.dispose();
    super.dispose();
  }

  /// A test result is only valid for the address it tested: typing something else hides it.
  void _fieldChanged() {
    if (_working != null && widget.server.check(_field.text).url != _working) {
      setState(() {
        _working = null;
        _message = null;
      });
    }
  }

  /// "Use this address" is offered: the field holds a tested, working server not yet in use.
  bool get _canSwitch => _working != null && _working != widget.server.current;

  void _show(String message, {required bool error}) => setState(() {
        _message = message;
        _messageIsError = error;
      });

  Future<void> _scan() async {
    final text = await widget.scanner(context, widget.language);
    if (text == null || !mounted) return;
    _field.text = text;
    await _test();
  }

  Future<void> _test() async {
    setState(() {
      _busy = true;
      _working = null;
      _message = _s.testing;
      _messageIsError = false;
    });
    final result = await widget.server.test(_field.text);
    if (!mounted) return;
    setState(() {
      _busy = false;
      _working = result.isOk ? widget.server.check(_field.text).url : null;
    });
    if (!result.isOk) {
      _show(_s.result(result), error: true);
    } else {
      _show(_canSwitch ? _s.connectedTapUse : _s.alreadyInUse, error: false);
    }
  }

  Future<void> _apply(String? address) async {
    setState(() => _busy = true);
    final problem = await widget.server.apply(address);
    if (!mounted) return;
    setState(() => _busy = false);
    if (problem != null) {
      _show(_s.problem(problem), error: true);
      return;
    }
    _field.text = widget.server.current;
    _working = null;
    _show(_s.saved(widget.server.current), error: false);
    widget.onChanged?.call();
  }

  @override
  Widget build(BuildContext context) {
    final s = _s;
    final theme = Theme.of(context);
    return ExpansionTile(
      key: const Key('settings.advanced'),
      tilePadding: EdgeInsets.zero,
      childrenPadding: const EdgeInsets.only(bottom: 8),
      expandedCrossAxisAlignment: CrossAxisAlignment.start,
      title: Text(s.advanced),
      children: [
        Text(s.serverAddress, style: theme.textTheme.titleSmall),
        const SizedBox(height: 4),
        Text(s.inUse(widget.server.current), key: const Key('server.current'), style: theme.textTheme.bodySmall),
        const SizedBox(height: 8),
        TextField(
          key: const Key('server.field'),
          controller: _field,
          enabled: !_busy,
          keyboardType: TextInputType.url,
          autocorrect: false,
          decoration: InputDecoration(border: const OutlineInputBorder(), hintText: s.fieldHint, isDense: true),
        ),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 4,
          children: [
            OutlinedButton.icon(
              key: const Key('server.scan'),
              onPressed: _busy ? null : _scan,
              icon: const Icon(Icons.qr_code_scanner),
              label: Text(s.scanQr),
            ),
            OutlinedButton.icon(
              key: const Key('server.test'),
              onPressed: _busy ? null : _test,
              icon: const Icon(Icons.wifi_find),
              label: Text(s.testConnection),
            ),
          ],
        ),
        if (_canSwitch)
          // The next step after a successful test, in one green box: hard to miss.
          Container(
            key: const Key('server.connected'),
            margin: const EdgeInsets.only(top: 8),
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: const Color(0xFFDCFCE7),
              border: Border.all(color: const Color(0xFF15803D)),
              borderRadius: BorderRadius.circular(8),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(Icons.check_circle, color: Color(0xFF15803D)),
                    const SizedBox(width: 8),
                    Expanded(child: Text(_message ?? s.connectedTapUse, key: const Key('server.message'))),
                  ],
                ),
                const SizedBox(height: 8),
                FilledButton.icon(
                  key: const Key('server.apply'),
                  onPressed: _busy ? null : () => _apply(_field.text),
                  icon: const Icon(Icons.swap_horiz),
                  label: Text(s.useAddress),
                ),
              ],
            ),
          )
        else if (_message != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              _message!,
              key: const Key('server.message'),
              style: TextStyle(color: _messageIsError ? theme.colorScheme.error : const Color(0xFF15803D)),
            ),
          ),
        const SizedBox(height: 4),
        Text(s.loggedOutNote, style: theme.textTheme.bodySmall),
        if (!widget.server.isDefault)
          TextButton(
            key: const Key('server.default'),
            onPressed: _busy ? null : () => _apply(null),
            child: Text('${s.useDefault} (${widget.server.defaultAddress})'),
          ),
      ],
    );
  }
}

/// The small label that marks the LAN demo build in Settings (decided at build time).
class LanDemoLabel extends StatelessWidget {
  const LanDemoLabel({super.key, required this.language});
  final AppLanguage language;

  @override
  Widget build(BuildContext context) {
    final s = ServerStrings(language);
    return Container(
      key: const Key('settings.lanDemoLabel'),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: const Color(0xFFFEF3C7),
        border: Border.all(color: const Color(0xFFB45309)),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.science_outlined, size: 20, color: Color(0xFFB45309)),
          const SizedBox(width: 8),
          Expanded(
            child: Text.rich(TextSpan(children: [
              TextSpan(text: '${s.lanDemoTitle}. ', style: const TextStyle(fontWeight: FontWeight.bold)),
              TextSpan(text: s.lanDemoBody),
            ])),
          ),
        ],
      ),
    );
  }
}
