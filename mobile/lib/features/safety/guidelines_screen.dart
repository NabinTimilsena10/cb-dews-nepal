import 'package:material_ui/material_ui.dart';

import '../../core/language.dart';
import '../offline/offline_bundle.dart';
import '../offline/offline_content.dart';
import 'safety_strings.dart';
import 'saved_status.dart';

/// Safety guidelines for one hazard at a time, grouped before / during / after.
/// Shown from the saved offline bundle, so it works without a connection.
class GuidelinesScreen extends StatefulWidget {
  const GuidelinesScreen({
    super.key,
    required this.content,
    required this.language,
    this.leading,
    this.actions = const [],
  });

  final OfflineContent content;
  final AppLanguage language;

  /// App bar buttons (the SOS button on the left, the language switch on the right).
  final Widget? leading;
  final List<Widget> actions;

  @override
  State<GuidelinesScreen> createState() => _GuidelinesScreenState();
}

class _GuidelinesScreenState extends State<GuidelinesScreen> {
  GuidelineHazard? _hazard; // null = the first one that has guidelines

  static const _phaseIcons = {
    GuidelinePhase.before: Icons.checklist,
    GuidelinePhase.during: Icons.warning_amber,
    GuidelinePhase.after: Icons.home_outlined,
  };

  @override
  Widget build(BuildContext context) {
    final s = SafetyStrings(widget.language);
    return Scaffold(
      appBar: AppBar(title: Text(s.safetyTitle), leading: widget.leading, actions: widget.actions),
      body: ListenableBuilder(
        listenable: widget.content,
        builder: (context, _) {
          final all = widget.content.guidelines;
          final hazards = GuidelineHazard.values.where((h) => all.any((g) => g.hazard == h)).toList();
          final hazard = hazards.contains(_hazard) ? _hazard! : hazards.firstOrNull;
          // Grouped by phase below (before -> during -> after); within a phase by order.
          final shown = all.where((g) => g.hazard == hazard).toList()..sort((a, b) => a.order.compareTo(b.order));
          final sources = {for (final g in shown) g.sourceName};

          return Column(
            children: [
              SavedStatus(content: widget.content, strings: s),
              Expanded(
                child: RefreshIndicator(
                  onRefresh: widget.content.refresh,
                  child: ListView(
                    physics: const AlwaysScrollableScrollPhysics(),
                    padding: const EdgeInsets.all(12),
                    children: [
                      if (hazard == null)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: 48),
                          child: Text(
                            widget.content.origin == ContentOrigin.builtIn || widget.content.origin == ContentOrigin.none
                                ? s.notDownloaded
                                : s.noGuidelines,
                            textAlign: TextAlign.center,
                          ),
                        )
                      else ...[
                        Wrap(
                          spacing: 8,
                          runSpacing: 4,
                          children: [
                            for (final h in hazards)
                              ChoiceChip(
                                key: Key('guidelines.hazard.${h.name}'),
                                label: Text(s.hazard(h)),
                                selected: h == hazard,
                                onSelected: (_) => setState(() => _hazard = h),
                              ),
                          ],
                        ),
                        const SizedBox(height: 12),
                        if (shown.any((g) => g.isPrototype)) _PrototypeNote(text: s.prototypeNote),
                        for (final phase in GuidelinePhase.values)
                          if (shown.any((g) => g.phase == phase)) ...[
                            Padding(
                              padding: const EdgeInsets.only(top: 16, bottom: 8),
                              child: Row(
                                children: [
                                  Icon(_phaseIcons[phase], color: Theme.of(context).colorScheme.primary),
                                  const SizedBox(width: 8),
                                  Text(s.phase(phase), style: Theme.of(context).textTheme.titleLarge),
                                ],
                              ),
                            ),
                            for (final g in shown.where((g) => g.phase == phase))
                              Card(
                                key: Key('guideline.${g.id}'),
                                margin: const EdgeInsets.only(bottom: 8),
                                child: Padding(
                                  padding: const EdgeInsets.all(14),
                                  child: Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(g.title(widget.language), style: Theme.of(context).textTheme.titleMedium),
                                      const SizedBox(height: 6),
                                      Text(g.body(widget.language), style: Theme.of(context).textTheme.bodyLarge),
                                    ],
                                  ),
                                ),
                              ),
                          ],
                        const SizedBox(height: 8),
                        Text('${s.source}: ${sources.join('; ')}', style: Theme.of(context).textTheme.bodySmall),
                      ],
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

class _PrototypeNote extends StatelessWidget {
  const _PrototypeNote({required this.text});
  final String text;

  @override
  Widget build(BuildContext context) => Container(
        key: const Key('guidelines.prototype'),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          color: Colors.amber.shade50,
          border: Border.all(color: Colors.amber.shade400),
          borderRadius: BorderRadius.circular(8),
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Icon(Icons.info_outline, color: Colors.brown.shade700),
            const SizedBox(width: 8),
            Expanded(child: Text(text)),
          ],
        ),
      );
}
