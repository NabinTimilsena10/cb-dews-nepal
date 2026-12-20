import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart' show rootBundle;

import '../../core/api_client.dart';
import '../../core/errors.dart';
import '../../core/single_flight.dart';
import 'offline_bundle.dart';
import 'offline_store.dart';

/// Where the content on screen came from.
enum ContentOrigin {
  /// Nothing yet (only while the very first start is loading).
  none,

  /// The emergency numbers built into the app; the phone has never downloaded the bundle.
  builtIn,

  /// The copy saved on the phone (the last download failed or has not finished yet).
  saved,

  /// Downloaded from the server during this session (and saved).
  fresh,
}

/// Something kept on the phone for use without a connection, as far as the "Saved on ..."
/// line (SavedStatus) needs to know: the offline bundle, and the current risk levels.
abstract interface class SavedCopy implements Listenable {
  ContentOrigin get origin;

  /// When the shown copy was downloaded and saved on this phone.
  DateTime? get savedAt;

  /// Why the last download failed, or null if it worked.
  AppException? get lastError;
  bool get refreshing;

  /// Download again.
  Future<void> refresh();
}

/// The offline bundle for the Safety, Contacts and Centres screens and the SOS button.
///
/// On [start]: show the copy saved on the phone straight away (or the built-in emergency
/// numbers if there is none), then download a new copy in the background. [refresh]
/// downloads again (pull to refresh, app back in the foreground). A failed download never
/// removes what is on screen: the screens then say "No connection, saved on (date)".
class OfflineContent extends ChangeNotifier implements SavedCopy {
  OfflineContent({
    required this._api,
    required this._store,
    Future<String> Function()? loadBuiltIn,
    DateTime Function()? clock,
  })  : _loadBuiltIn = loadBuiltIn ?? (() => rootBundle.loadString(builtInAsset)),
        _clock = clock ?? DateTime.now;

  static const path = '/api/offline-bundle/';
  static const builtInAsset = 'assets/offline/built_in_contacts.json';

  final ApiClient _api;
  final OfflineStore _store;
  final Future<String> Function() _loadBuiltIn;
  final DateTime Function() _clock;
  final _singleFlight = SingleFlight<String>();

  OfflineBundle? _bundle;
  DateTime? _savedAt;
  ContentOrigin _origin = ContentOrigin.none;
  AppException? _lastError;
  bool _refreshing = false;

  /// What to show, or null before anything was loaded.
  OfflineBundle? get bundle => _bundle;

  /// When the shown copy was downloaded and saved on this phone (null for built-in data).
  @override
  DateTime? get savedAt => _savedAt;
  @override
  ContentOrigin get origin => _origin;

  /// Why the last download failed, or null if it worked (or none was tried yet).
  @override
  AppException? get lastError => _lastError;
  @override
  bool get refreshing => _refreshing;

  List<EmergencyContact> get contacts => _bundle?.contacts ?? const [];
  List<SafetyGuideline> get guidelines => _bundle?.guidelines ?? const [];
  List<MapWard> get wards => _bundle?.wards ?? const [];
  List<EvacuationCentre> get centres => _bundle?.centres ?? const [];

  /// The first national number of [category] (e.g. police 100), or null if unknown.
  EmergencyContact? national(ContactCategory category) => _bundle?.national(category);

  /// Show the saved copy (or the built-in numbers), then download a new one.
  Future<void> start() async {
    final saved = await _store.load();
    if (saved != null) {
      _show(saved.bundle, saved.savedAt, ContentOrigin.saved);
    } else {
      final builtIn = await _readBuiltIn();
      if (builtIn != null) _show(builtIn, null, ContentOrigin.builtIn);
    }
    await refresh();
  }

  /// Download the bundle and save it. Several calls at once share one download.
  @override
  Future<void> refresh() => _singleFlight.run('bundle', _download);

  Future<void> _download() async {
    _refreshing = true;
    notifyListeners();
    try {
      final json = await _api.getJson(path);
      final bundle = OfflineBundle.fromJson(json); // checked before it replaces anything
      final now = _clock();
      await _store.save(json, now);
      _lastError = null;
      _show(bundle, now, ContentOrigin.fresh);
    } on AppException catch (e) {
      _lastError = e;
      debugPrint('Offline bundle not downloaded: $e');
    } finally {
      _refreshing = false;
      notifyListeners();
    }
  }

  void _show(OfflineBundle bundle, DateTime? savedAt, ContentOrigin origin) {
    _bundle = bundle;
    _savedAt = savedAt;
    _origin = origin;
    notifyListeners();
  }

  Future<OfflineBundle?> _readBuiltIn() async {
    try {
      final json = jsonDecode(await _loadBuiltIn()) as Map<String, dynamic>;
      return OfflineBundle(
        version: 'built-in',
        contacts: [for (final c in json['contacts'] as List) EmergencyContact.fromJson(c as Map<String, dynamic>)],
        guidelines: const [],
        wards: const [],
        centres: const [],
      );
    } on Object catch (e) {
      debugPrint('Built-in emergency numbers not readable: $e');
      return null;
    }
  }
}
