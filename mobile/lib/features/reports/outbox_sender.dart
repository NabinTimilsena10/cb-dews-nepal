import 'dart:async';

import 'package:flutter/foundation.dart';

import '../../core/errors.dart';
import 'outbox.dart';
import 'report_draft.dart';
import 'report_models.dart';

/// Sends one report with its photos, as account [ownerId]: it must refuse if a different
/// account is logged in. ReportsRepository.submit in the app; a fake in tests.
typedef SubmitReport = Future<MyReport> Function(ReportDraft draft, List<Uint8List> photos, {required int ownerId});

/// What happened to one report when it was sent.
sealed class SendResult {
  const SendResult();
}

class Sent extends SendResult {
  const Sent(this.report);
  final MyReport report;
}

class NotSent extends SendResult {
  const NotSent(this.entry);
  final OutboxEntry entry; // still in the outbox, with the problem recorded
}

/// Sends the reports in the outbox. A report is ALWAYS saved in the outbox first (see
/// [submitNew]), and removed only after the server confirms it, so a report is never lost:
/// not if the network is down, the server refuses it, or the app is closed meanwhile.
///
/// Automatic retries of "waiting" reports happen:
///   - when the app starts ([start]),
///   - when the phone gets a network connection again ([onlineEvents]),
///   - every [retryEvery] while the app is open (in case the server itself was down),
///   - after logging in (if the login had ended).
/// "Needs attention" reports (refused by the server) are only retried by the user ([retryAll]).
///
/// Every report belongs to the account that made it. Only the reports of the account that is
/// logged in now ([currentUserId]) are sent, listed and counted; the others wait on the phone
/// until their own account logs in again (or are deleted when that account logs out).
class OutboxSender extends ChangeNotifier {
  OutboxSender({
    required this.outbox,
    required this.submitReport,
    required this.currentUserId,
    this.onlineEvents,
    this.retryEvery = const Duration(minutes: 2),
    DateTime Function()? clock,
  }) : _clock = clock ?? DateTime.now;

  final Outbox outbox;
  final SubmitReport submitReport;

  /// The id of the logged-in user, or null when logged out.
  final int? Function() currentUserId;

  /// Fires when the phone gets a network connection again.
  final Stream<void>? onlineEvents;
  final Duration retryEvery;
  final DateTime Function() _clock;

  List<OutboxEntry> _entries = [];
  Future<void>? _running; // one pass over the outbox at a time
  StreamSubscription<void>? _onlineSubscription;
  Timer? _timer;

  /// Called with each report the server confirmed (e.g. to refresh My reports).
  void Function(MyReport report)? onSent;

  /// The logged-in user's reports still on the phone, oldest first (none when logged out).
  List<OutboxEntry> get entries {
    final user = currentUserId();
    return List.unmodifiable(_entries.where((e) => e.isVisibleTo(user)));
  }
  bool get isSending => _running != null;

  /// Load the outbox, try to send it, and keep retrying automatically.
  Future<void> start() async {
    _entries = await outbox.list();
    notifyListeners();
    _onlineSubscription ??= onlineEvents?.listen((_) => sendWaiting());
    _timer ??= Timer.periodic(retryEvery, (_) {
      if (_entries.isNotEmpty) sendWaiting();
    });
    await sendWaiting();
  }

  @override
  void dispose() {
    _onlineSubscription?.cancel();
    _timer?.cancel();
    super.dispose();
  }

  /// Save a new report of the logged-in user on the phone, then try to send it straight away.
  Future<SendResult> submitNew(ReportDraft draft, List<Uint8List> photos) async {
    final owner = currentUserId();
    if (owner == null) throw StateError('log in before reporting');
    final entry = await outbox.add(draft, photos, ownerId: owner, now: _clock());
    _entries = [..._entries, entry];
    notifyListeners();
    await _running; // let a pass in progress finish, so the report is not sent twice at once
    return _guarded(() => _send(entry));
  }

  /// Retry the "waiting" reports whose wait is over (automatic triggers).
  Future<void> sendWaiting() => _pass(manual: false);

  /// Retry everything now, including reports the server refused (the user's "Try again").
  Future<void> retryAll() => _pass(manual: true);

  /// Delete a report from the phone without sending it (the user's choice).
  Future<void> discard(String id) async {
    await outbox.remove(id);
    _entries = _entries.where((e) => e.id != id).toList();
    notifyListeners();
  }

  /// Delete all of the logged-in user's waiting reports (their choice when logging out).
  Future<void> discardMine() async {
    await _running; // not while one of them is being sent
    for (final entry in entries) {
      await discard(entry.id);
    }
  }

  Future<void> _pass({required bool manual}) {
    final running = _running;
    if (running != null) return running;
    return _guarded(() async {
      final now = _clock();
      final user = currentUserId();
      for (final entry in List.of(_entries)) {
        if (!entry.canBeSentBy(user)) continue; // another account's report, or logged out
        final due = manual ||
            (entry.state == OutboxState.waiting && (entry.notBefore == null || !now.isBefore(entry.notBefore!)));
        if (!due) continue;
        final result = await _send(entry);
        // The server is unreachable: the rest would fail the same way; try again later.
        if (result is NotSent && entry.state == OutboxState.waiting && result.entry.problem == OutboxProblem.network) {
          break;
        }
      }
    });
  }

  /// Run [work] as the one running pass, and tell listeners when it starts and ends.
  Future<T> _guarded<T>(Future<T> Function() work) {
    final completer = Completer<void>();
    _running = completer.future;
    notifyListeners();
    return work().whenComplete(() {
      _running = null;
      completer.complete();
      notifyListeners();
    });
  }

  Future<SendResult> _send(OutboxEntry entry) async {
    final owner = entry.ownerId;
    if (owner == null || !entry.canBeSentBy(currentUserId())) return NotSent(entry); // not this account's
    try {
      final report = await submitReport(entry.draft, await outbox.photos(entry), ownerId: owner);
      await outbox.remove(entry.id);
      _replace(entry.id, null);
      onSent?.call(report);
      return Sent(report);
    } on AppException catch (e) {
      final failed = switch (e) {
        NetworkException() => entry.failed(OutboxProblem.network),
        RateLimitedException(:final retryAfter) => entry.failed(
            OutboxProblem.rateLimited,
            notBefore: _clock().add(retryAfter ?? const Duration(minutes: 10)),
          ),
        UnauthorizedException() => entry.failed(OutboxProblem.needsLogin),
        ValidationException(:final allMessages) => entry.failed(OutboxProblem.rejected, serverMessages: allMessages),
        ServerException() || DataFormatException() => entry.failed(OutboxProblem.server),
      };
      await outbox.save(failed);
      _replace(entry.id, failed);
      return NotSent(failed);
    } on Object catch (e) {
      // E.g. a photo file could not be read. Keep the report and let the user decide.
      debugPrint('Outbox report ${entry.id} could not be sent: $e');
      final failed = entry.failed(OutboxProblem.rejected, serverMessages: ['$e']);
      await outbox.save(failed);
      _replace(entry.id, failed);
      return NotSent(failed);
    }
  }

  void _replace(String id, OutboxEntry? updated) {
    _entries = [
      for (final e in _entries)
        if (e.id != id) e else ?updated,
    ];
    notifyListeners();
  }
}
