import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:path_provider/path_provider.dart';

import 'report_draft.dart';

/// Why an outbox report has not been sent yet.
enum OutboxState {
  /// Waiting for the network or the server; it is retried automatically.
  waiting,

  /// The server refused it (e.g. a photo it could not read). Retried only when the user
  /// taps "Try again"; the user can also delete it. Never deleted by the app itself.
  needsAttention,
}

/// What went wrong on the last try. Shown in the user's language by ReportStrings.
enum OutboxProblem { network, server, rateLimited, needsLogin, rejected }

/// One report saved on the phone until the server has confirmed it.
///
/// It belongs to the account that made it ([ownerId]) and is only ever sent while that
/// account is logged in: never under someone else's login on the same phone.
class OutboxEntry {
  const OutboxEntry({
    required this.ownerId,
    required this.draft,
    required this.photoCount,
    required this.createdAt,
    this.state = OutboxState.waiting,
    this.attempts = 0,
    this.problem,
    this.serverMessages = const [],
    this.notBefore,
  });

  /// The user id of the account that made the report. Null only for reports saved by an
  /// older app version, which did not record it: those are never sent, only deleted.
  final int? ownerId;
  final ReportDraft draft;
  final int photoCount;
  final DateTime createdAt;
  final OutboxState state;
  final int attempts;

  /// The last problem, or null if it was never tried.
  final OutboxProblem? problem;

  /// The server's reasons when it refused the report (problem == rejected).
  final List<String> serverMessages;

  /// Do not retry automatically before this time (the server asked us to wait).
  final DateTime? notBefore;

  String get id => draft.clientRef;

  /// Whether this report may be sent while user [userId] is logged in.
  bool canBeSentBy(int? userId) => userId != null && ownerId == userId;

  /// Whether the logged-in user [userId] sees it in My reports (their own, and the old
  /// ones without an owner, so they can be deleted).
  bool isVisibleTo(int? userId) => userId != null && (ownerId == userId || ownerId == null);

  /// The entry after one more failed try.
  OutboxEntry failed(OutboxProblem problem, {List<String> serverMessages = const [], DateTime? notBefore}) => OutboxEntry(
        ownerId: ownerId,
        draft: draft,
        photoCount: photoCount,
        createdAt: createdAt,
        state: problem == OutboxProblem.rejected ? OutboxState.needsAttention : OutboxState.waiting,
        attempts: attempts + 1,
        problem: problem,
        serverMessages: serverMessages,
        notBefore: notBefore,
      );

  Map<String, Object?> toJson() => {
        'owner_id': ownerId,
        'draft': draft.toJson(),
        'photo_count': photoCount,
        'created_at': createdAt.toUtc().toIso8601String(),
        'state': state.name,
        'attempts': attempts,
        'problem': problem?.name,
        'server_messages': serverMessages,
        'not_before': notBefore?.toUtc().toIso8601String(),
      };

  factory OutboxEntry.fromJson(Map<String, dynamic> json) => OutboxEntry(
        ownerId: json['owner_id'] as int?,
        draft: ReportDraft.fromJson(json['draft'] as Map<String, dynamic>),
        photoCount: json['photo_count'] as int,
        createdAt: DateTime.parse(json['created_at'] as String),
        state: OutboxState.values.firstWhere((s) => s.name == json['state'], orElse: () => OutboxState.waiting),
        attempts: json['attempts'] as int? ?? 0,
        problem: OutboxProblem.values.where((p) => p.name == json['problem']).firstOrNull,
        serverMessages: [for (final m in (json['server_messages'] as List?) ?? const []) '$m'],
        notBefore: json['not_before'] == null ? null : DateTime.parse(json['not_before'] as String),
      );
}

/// Reports waiting to be sent, kept as files so they survive the app being closed or the
/// phone restarting:
///
/// ```text
/// (app files)/outbox/(client_ref)/photo_0.jpg, photo_1.jpg, ...
/// (app files)/outbox/(client_ref)/entry.json     (written last)
/// ```
///
/// entry.json is written last, and through a temporary file that is then renamed, so a
/// folder either holds a complete report or is ignored. A report is only removed after the
/// server has confirmed it (or when the user deletes it).
class Outbox {
  Outbox(this.directory);

  final Directory directory;

  static Future<Outbox> open() async =>
      Outbox(Directory('${(await getApplicationSupportDirectory()).path}/outbox'));

  static const _entryFile = 'entry.json';

  Directory _folder(String id) => Directory('${directory.path}/$id');
  File _photo(String id, int index) => File('${_folder(id).path}/photo_$index.jpg');

  /// Save a new report of user [ownerId] with its (already compressed) photos.
  Future<OutboxEntry> add(ReportDraft draft, List<Uint8List> photos, {required int ownerId, DateTime? now}) async {
    final folder = _folder(draft.clientRef);
    await folder.create(recursive: true);
    for (var i = 0; i < photos.length; i++) {
      await _photo(draft.clientRef, i).writeAsBytes(photos[i], flush: true);
    }
    final entry = OutboxEntry(ownerId: ownerId, draft: draft, photoCount: photos.length, createdAt: now ?? DateTime.now());
    await save(entry);
    return entry;
  }

  /// Write an entry's details (after adding, or after a send attempt).
  Future<void> save(OutboxEntry entry) async {
    final folder = _folder(entry.id);
    if (!await folder.exists()) return; // deleted meanwhile
    final temp = File('${folder.path}/$_entryFile.tmp');
    await temp.writeAsString(jsonEncode(entry.toJson()), flush: true);
    await temp.rename('${folder.path}/$_entryFile');
  }

  /// All complete entries, oldest first.
  Future<List<OutboxEntry>> list() async {
    if (!await directory.exists()) return [];
    final entries = <OutboxEntry>[];
    await for (final item in directory.list()) {
      if (item is! Directory) continue;
      final file = File('${item.path}/$_entryFile');
      if (!await file.exists()) continue; // interrupted while saving: no complete report
      try {
        entries.add(OutboxEntry.fromJson(jsonDecode(await file.readAsString()) as Map<String, dynamic>));
      } on Object {
        continue; // unreadable; left on disk rather than deleted
      }
    }
    entries.sort((a, b) => a.createdAt.compareTo(b.createdAt));
    return entries;
  }

  Future<List<Uint8List>> photos(OutboxEntry entry) async => [
        for (var i = 0; i < entry.photoCount; i++) await _photo(entry.id, i).readAsBytes(),
      ];

  /// Remove a report and its photos (after the server confirmed it, or the user deleted it).
  Future<void> remove(String id) async {
    final folder = _folder(id);
    if (await folder.exists()) await folder.delete(recursive: true);
  }
}
