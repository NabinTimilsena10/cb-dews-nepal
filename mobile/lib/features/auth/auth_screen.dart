import 'package:material_ui/material_ui.dart';

import '../../core/errors.dart';
import '../../core/language.dart';
import 'auth_session.dart';
import 'auth_strings.dart';
import 'auth_validators.dart';

/// Log in or register (switch at the top). Closes with `true` once logged in.
/// [explainWhy]: show why an account is needed (when opened from "Report a hazard").
class AuthScreen extends StatefulWidget {
  const AuthScreen({super.key, required this.session, required this.language, this.explainWhy = false});

  final AuthSession session;
  final AppLanguage language;
  final bool explainWhy;

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final _form = GlobalKey<FormState>();
  final _phone = TextEditingController();
  final _name = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();

  bool _registering = false;
  bool _showPassword = false;
  bool _busy = false;
  late AppLanguage _messageLanguage = widget.language;

  /// The server's reasons, per field, from the last attempt. Cleared when the field changes.
  Map<String, List<String>> _serverErrors = {};
  String? _generalError;

  @override
  void dispose() {
    for (final c in [_phone, _name, _password, _confirm]) {
      c.dispose();
    }
    super.dispose();
  }

  AuthStrings get _s => AuthStrings(widget.language);

  @override
  Widget build(BuildContext context) {
    final s = _s;
    return Scaffold(
      appBar: AppBar(title: Text(_registering ? s.register : s.logIn)),
      body: SafeArea(
        child: Form(
          key: _form,
          child: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              if (widget.explainWhy) ...[
                Text(s.loginNeededTitle, style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 4),
                Text(s.loginNeededReason),
                const SizedBox(height: 16),
              ],
              SegmentedButton<bool>(
                segments: [
                  ButtonSegment(value: false, label: Text(s.logIn), icon: const Icon(Icons.login)),
                  ButtonSegment(value: true, label: Text(s.register), icon: const Icon(Icons.person_add_alt)),
                ],
                selected: {_registering},
                onSelectionChanged: _busy
                    ? null
                    : (v) => setState(() {
                          _registering = v.first;
                          _serverErrors = {};
                          _generalError = null;
                        }),
              ),
              const SizedBox(height: 16),
              TextFormField(
                key: const Key('auth.phone'),
                controller: _phone,
                keyboardType: TextInputType.phone,
                autofillHints: const [AutofillHints.telephoneNumber],
                decoration: InputDecoration(
                  labelText: s.phone,
                  hintText: s.phoneHint,
                  prefixIcon: const Icon(Icons.phone_android),
                  errorText: _serverError('phone'),
                  errorMaxLines: 3,
                ),
                onChanged: (_) => _clearServerError('phone'),
                validator: (v) => _problem(checkPhone(v ?? '')),
              ),
              if (_registering) ...[
                const SizedBox(height: 12),
                TextFormField(
                  key: const Key('auth.name'),
                  controller: _name,
                  textCapitalization: TextCapitalization.words,
                  autofillHints: const [AutofillHints.name],
                  decoration: InputDecoration(
                    labelText: s.fullName,
                    prefixIcon: const Icon(Icons.person_outline),
                    errorText: _serverError('full_name'),
                  ),
                  onChanged: (_) => _clearServerError('full_name'),
                  validator: (v) => _problem(checkFullName(v ?? '')),
                ),
              ],
              const SizedBox(height: 12),
              TextFormField(
                key: const Key('auth.password'),
                controller: _password,
                obscureText: !_showPassword,
                autofillHints: [_registering ? AutofillHints.newPassword : AutofillHints.password],
                decoration: InputDecoration(
                  labelText: s.password,
                  helperText: _registering ? s.passwordHelp : null,
                  helperMaxLines: 2,
                  errorMaxLines: 4,
                  prefixIcon: const Icon(Icons.lock_outline),
                  errorText: _serverError('password'),
                  suffixIcon: IconButton(
                    tooltip: _showPassword ? s.hidePassword : s.showPassword,
                    icon: Icon(_showPassword ? Icons.visibility_off : Icons.visibility),
                    onPressed: () => setState(() => _showPassword = !_showPassword),
                  ),
                ),
                onChanged: (_) => _clearServerError('password'),
                validator: (v) => _problem(
                  _registering ? checkNewPassword(v ?? '', phone: _phone.text) : checkLoginPassword(v ?? ''),
                ),
              ),
              if (_registering) ...[
                const SizedBox(height: 12),
                TextFormField(
                  key: const Key('auth.confirm'),
                  controller: _confirm,
                  obscureText: !_showPassword,
                  decoration: InputDecoration(labelText: s.confirmPassword, prefixIcon: const Icon(Icons.lock_outline)),
                  validator: (v) => _problem(checkConfirm(_password.text, v ?? '')),
                ),
                const SizedBox(height: 16),
                Text(s.messageLanguage, style: Theme.of(context).textTheme.labelLarge),
                SegmentedButton<AppLanguage>(
                  segments: const [
                    ButtonSegment(value: AppLanguage.ne, label: Text('नेपाली')),
                    ButtonSegment(value: AppLanguage.en, label: Text('English')),
                  ],
                  selected: {_messageLanguage},
                  onSelectionChanged: (v) => setState(() => _messageLanguage = v.first),
                ),
              ],
              if (_generalError != null) ...[
                const SizedBox(height: 16),
                _ErrorBox(message: _generalError!),
              ],
              const SizedBox(height: 24),
              FilledButton.icon(
                key: const Key('auth.submit'),
                onPressed: _busy ? null : _submit,
                icon: _busy
                    ? const SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2))
                    : Icon(_registering ? Icons.person_add_alt : Icons.login),
                label: Text(_registering ? s.register : s.logIn),
              ),
            ],
          ),
        ),
      ),
    );
  }

  String? _problem(FieldProblem? p) => p == null ? null : _s.problem(p);

  String? _serverError(String field) {
    final messages = _serverErrors[field];
    return messages == null || messages.isEmpty ? null : messages.join(' ');
  }

  void _clearServerError(String field) {
    if (_serverErrors.containsKey(field)) setState(() => _serverErrors = {..._serverErrors}..remove(field));
  }

  Future<void> _submit() async {
    setState(() {
      _serverErrors = {};
      _generalError = null;
    });
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    final phone = normalisePhone(_phone.text);
    try {
      final user = _registering
          ? await widget.session.register(
              phone: phone,
              fullName: _name.text.trim(),
              password: _password.text,
              language: _messageLanguage,
            )
          : await widget.session.login(phone: phone, password: _password.text);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(_s.welcome(user.fullName))));
      Navigator.of(context).pop(true);
    } on ValidationException catch (e) {
      setState(() {
        _serverErrors = e.fieldErrors;
        // Errors for fields not on this form still need to be seen.
        final unplaced = [
          ...e.general,
          for (final entry in e.fieldErrors.entries)
            if (!{'phone', 'full_name', 'password'}.contains(entry.key)) ...entry.value,
        ];
        _generalError = unplaced.isEmpty ? null : unplaced.join(' ');
      });
    } on UnauthorizedException catch (e) {
      // A staff account gets "use the dashboard"; anything else is a wrong number or password.
      setState(() => _generalError = e.isStaffAccount ? AppStrings(widget.language).errorMessage(e) : _s.wrongLogin);
    } on AppException catch (e) {
      setState(() => _generalError = AppStrings(widget.language).errorMessage(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox({required this.message});
  final String message;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: scheme.errorContainer, borderRadius: BorderRadius.circular(8)),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(Icons.error_outline, color: scheme.onErrorContainer),
          const SizedBox(width: 8),
          Expanded(child: Text(message, style: TextStyle(color: scheme.onErrorContainer))),
        ],
      ),
    );
  }
}
