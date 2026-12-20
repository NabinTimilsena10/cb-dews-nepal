import 'package:material_ui/material_ui.dart';

/// One tab of the bottom bar.
class HomeTab {
  const HomeTab({required this.key, required this.icon, required this.selectedIcon, required this.label, required this.build});

  /// Identifies the tab in tests, e.g. "safety" -> Key('tab.safety').
  final String key;
  final IconData icon;
  final IconData selectedIcon;
  final String label;
  final WidgetBuilder build;
}

/// The main screen after setup: a bottom bar with the tabs (Alerts, Safety, Contacts,
/// Centres). Each tab is built the first time it is opened, then kept (so a list keeps its
/// place, and the Centres tab does not read the location before the user opens it).
class HomeShell extends StatefulWidget {
  const HomeShell({super.key, required this.tabs});

  final List<HomeTab> tabs;

  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _index = 0;
  final _opened = <int>{0};

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: IndexedStack(
        index: _index,
        children: [
          for (var i = 0; i < widget.tabs.length; i++)
            _opened.contains(i) ? widget.tabs[i].build(context) : const SizedBox.shrink(),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() {
          _index = i;
          _opened.add(i);
        }),
        destinations: [
          for (final tab in widget.tabs)
            NavigationDestination(
              key: Key('tab.${tab.key}'),
              icon: Icon(tab.icon),
              selectedIcon: Icon(tab.selectedIcon),
              label: tab.label,
            ),
        ],
      ),
    );
  }
}
