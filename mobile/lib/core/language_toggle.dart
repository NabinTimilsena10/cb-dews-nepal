import 'package:material_ui/material_ui.dart';

import 'language.dart';

/// App-bar button that switches between Nepali and English.
/// It shows the name of the OTHER language, the one you will switch to.
class LanguageToggle extends StatelessWidget {
  const LanguageToggle({super.key, required this.language, required this.onChanged});

  final AppLanguage language;
  final ValueChanged<AppLanguage> onChanged;

  @override
  Widget build(BuildContext context) {
    final strings = AppStrings(language);
    return Tooltip(
      message: strings.switchLanguageTooltip,
      child: TextButton.icon(
        style: TextButton.styleFrom(
          foregroundColor: Theme.of(context).colorScheme.onPrimary,
        ),
        icon: const Icon(Icons.translate),
        label: Text(strings.switchLanguage),
        onPressed: () =>
            onChanged(language == AppLanguage.ne ? AppLanguage.en : AppLanguage.ne),
      ),
    );
  }
}
