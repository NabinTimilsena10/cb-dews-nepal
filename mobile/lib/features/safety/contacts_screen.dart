import 'package:material_ui/material_ui.dart';

import '../../core/language.dart';
import '../../core/phone_actions.dart';
import '../offline/offline_bundle.dart';
import '../offline/offline_content.dart';
import 'safety_strings.dart';
import 'saved_status.dart';

/// Emergency numbers with a big "Call" button each (opens the phone's dialer), the date
/// each number was verified and its source. Works offline from the saved bundle, and even
/// on first start without a connection (built-in national numbers).
class ContactsScreen extends StatelessWidget {
  const ContactsScreen({
    super.key,
    required this.content,
    required this.language,
    required this.phone,
    this.wardIds = const [],
    this.leading,
    this.actions = const [],
  });

  final OfflineContent content;
  final AppLanguage language;
  final PhoneActions phone;

  /// The user's wards: their local numbers (if any) are listed first.
  final List<int> wardIds;
  final Widget? leading;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    final s = SafetyStrings(language);
    return Scaffold(
      appBar: AppBar(title: Text(s.contactsTitle), leading: leading, actions: actions),
      body: ListenableBuilder(
        listenable: content,
        builder: (context, _) {
          final contacts = [...content.contacts]..sort((a, b) => a.displayOrder.compareTo(b.displayOrder));
          final national = contacts.where((c) => c.wardId == null).toList();
          // Wards that have their own numbers: the user's wards first, then by id.
          int rank(int id) => wardIds.contains(id) ? 0 : 1;
          final localWardIds = {for (final c in contacts) ?c.wardId}.toList()
            ..sort((a, b) => rank(a) != rank(b) ? rank(a) - rank(b) : a - b);
          String wardName(int id) =>
              content.wards.where((w) => w.id == id).firstOrNull?.name(language) ?? AppStrings(language).wardFallback(id);

          return Column(
            children: [
              SavedStatus(content: content, strings: s),
              Expanded(
                child: RefreshIndicator(
                  onRefresh: content.refresh,
                  child: ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(12),
                    children: [
                      if (contacts.isEmpty)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 48),
                          child: Text(s.noContacts, textAlign: TextAlign.center),
                        ),
                      if (national.isNotEmpty) _Heading(s.nationalNumbers),
                      for (final c in national) ContactCard(contact: c, language: language, phone: phone),
                      for (final wardId in localWardIds) ...[
                        _Heading(s.wardNumbers(wardName(wardId))),
                        for (final c in contacts.where((c) => c.wardId == wardId))
                          ContactCard(contact: c, language: language, phone: phone),
                      ],
                      if (contacts.isNotEmpty)
                        Padding(
                          padding: const EdgeInsets.only(top: 8),
                          child: Text(s.localLater, style: Theme.of(context).textTheme.bodySmall),
                        ),
                    ],
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _Heading extends StatelessWidget {
  const _Heading(this.text);
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(4, 8, 4, 8),
        child: Text(text, style: Theme.of(context).textTheme.titleMedium),
      );
}

/// One number: name, a big red Call button, "Verified on" and the source.
class ContactCard extends StatelessWidget {
  const ContactCard({super.key, required this.contact, required this.language, required this.phone});

  final EmergencyContact contact;
  final AppLanguage language;
  final PhoneActions phone;

  static IconData icon(ContactCategory c) => switch (c) {
        ContactCategory.police => Icons.local_police,
        ContactCategory.fire => Icons.local_fire_department,
        ContactCategory.ambulance => Icons.emergency,
        ContactCategory.disaster => Icons.crisis_alert,
        ContactCategory.traffic => Icons.traffic,
        ContactCategory.other => Icons.phone,
      };

  @override
  Widget build(BuildContext context) {
    final s = SafetyStrings(language);
    final small = Theme.of(context).textTheme.bodySmall;
    return Card(
      key: Key('contact.${contact.phone}'),
      margin: const EdgeInsets.only(bottom: 10),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Icon(icon(contact.category), color: Theme.of(context).colorScheme.primary),
                const SizedBox(width: 10),
                Expanded(child: Text(contact.name(language), style: Theme.of(context).textTheme.titleMedium)),
              ],
            ),
            const SizedBox(height: 10),
            CallButton(phoneNumber: contact.phone, label: s.call(contact.phone), phone: phone, language: language),
            const SizedBox(height: 8),
            Text(s.verifiedOn(contact.verifiedOn), style: small),
            InkWell(
              onTap: contact.sourceUrl.isEmpty ? null : () => phone.openLink(contact.sourceUrl),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 4),
                child: Text.rich(
                  TextSpan(children: [
                    TextSpan(text: '${s.source}: '),
                    TextSpan(
                      text: contact.sourceName,
                      style: TextStyle(color: Theme.of(context).colorScheme.primary, decoration: TextDecoration.underline),
                    ),
                  ]),
                  style: small,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// A big red button that opens the dialer with [phoneNumber]. Says so if that fails.
class CallButton extends StatelessWidget {
  const CallButton({
    super.key,
    required this.phoneNumber,
    required this.label,
    required this.phone,
    required this.language,
    this.height = 52,
  });

  final String phoneNumber;
  final String label;
  final PhoneActions phone;
  final AppLanguage language;
  final double height;

  @override
  Widget build(BuildContext context) => FilledButton.icon(
        key: Key('call.$phoneNumber'),
        style: FilledButton.styleFrom(
          backgroundColor: Colors.red.shade800,
          foregroundColor: Colors.white,
          minimumSize: Size.fromHeight(height),
          textStyle: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.bold),
        ),
        icon: const Icon(Icons.call),
        label: Text(label, textAlign: TextAlign.center),
        onPressed: () async {
          final messenger = ScaffoldMessenger.maybeOf(context);
          if (!await phone.dial(phoneNumber)) {
            messenger?.showSnackBar(SnackBar(content: Text(SafetyStrings(language).dialFailed(phoneNumber))));
          }
        },
      );
}
