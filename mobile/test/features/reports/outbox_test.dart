import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:cb_dews_nepal/core/errors.dart';
import 'package:cb_dews_nepal/features/reports/outbox.dart';
import 'package:cb_dews_nepal/features/reports/outbox_sender.dart';
import 'package:cb_dews_nepal/features/reports/report_draft.dart';
import 'package:cb_dews_nepal/features/reports/report_models.dart';
import 'package:flutter_test/flutter_test.dart';

ReportDraft draft(String ref, {String text = 'River over the bridge'}) => ReportDraft(
      clientRef: ref,
      hazard: ReportHazard.flood,
      description: text,
      latitude: 28.205,
      longitude: 83.975,
      accuracyM: 8,
      observedAt: DateTime.utc(2026, 12, 19, 8),
    );

MyReport saved(int id) => MyReport(
      id: id,
      hazard: ReportHazard.flood,
      description: 'x',
      latitude: 28.205,
      longitude: 83.975,
      status: ReportStatus.submitted,
      observedAt: DateTime.utc(2026),
      createdAt: DateTime.utc(2026),
    );

/// Wait until the sender's retry pass (real file reads) has finished.
Future<void> untilIdle(OutboxSender s) async {
  for (var i = 0; i < 400 && s.isSending; i++) {
    await Future<void>.delayed(const Duration(milliseconds: 5));
  }
}

final photoA = Uint8List.fromList([0xFF, 0xD8, 1, 2, 3]);
final photoB = Uint8List.fromList([0xFF, 0xD8, 4, 5]);

void main() {
  late Directory temp;
  setUp(() async => temp = await Directory.systemTemp.createTemp('outbox_test'));
  tearDown(() async => temp.delete(recursive: true));

  group('persistence', () {
    test('a saved report, with its photos, is still there after a restart', () async {
      await Outbox(temp).add(draft('ref-1'), [photoA, photoB], ownerId: 1);

      final reopened = Outbox(temp); // like opening the app again
      final [entry] = await reopened.list();
      expect(entry.id, 'ref-1');
      expect(entry.ownerId, 1); // still tied to the account that made it
      expect(entry.draft.toFields(), draft('ref-1').toFields());
      expect(entry.state, OutboxState.waiting);
      expect(await reopened.photos(entry), [photoA, photoB]);
    });

    test('the outcome of a try is saved too', () async {
      final outbox = Outbox(temp);
      final entry = await outbox.add(draft('ref-1'), [], ownerId: 1);
      await outbox.save(entry.failed(OutboxProblem.rejected, serverMessages: ['Bad photo.']));
      final [again] = await Outbox(temp).list();
      expect(again.state, OutboxState.needsAttention);
      expect(again.problem, OutboxProblem.rejected);
      expect(again.serverMessages, ['Bad photo.']);
      expect(again.attempts, 1);
    });

    test('a report interrupted while saving (no entry.json yet) is ignored, not half-sent', () async {
      await Directory('${temp.path}/half-written').create();
      await File('${temp.path}/half-written/photo_0.jpg').writeAsBytes(photoA);
      expect(await Outbox(temp).list(), isEmpty);
    });

    test('oldest first, and removing deletes the photos too', () async {
      final outbox = Outbox(temp);
      await outbox.add(draft('new'), [photoA], ownerId: 1, now: DateTime(2026, 12, 19, 10));
      await outbox.add(draft('old'), [photoA], ownerId: 1, now: DateTime(2026, 12, 19, 9));
      expect([for (final e in await outbox.list()) e.id], ['old', 'new']);
      await outbox.remove('old');
      expect([for (final e in await outbox.list()) e.id], ['new']);
      expect(Directory('${temp.path}/old').existsSync(), isFalse);
    });
  });

  group('sending and retrying', () {
    late List<(ReportDraft, List<Uint8List>)> submitted;
    late List<int> submittedAs; // the account each report was sent as
    int? user; // the logged-in account (null = logged out)
    late List<Object> answers; // what the "server" does next: a MyReport or an exception
    late StreamController<void> online;
    late DateTime now;

    OutboxSender sender() => OutboxSender(
          outbox: Outbox(temp),
          onlineEvents: online.stream,
          clock: () => now,
          retryEvery: const Duration(days: 1), // the timer is not part of these tests
          currentUserId: () => user,
          submitReport: (d, photos, {required ownerId}) async {
            submitted.add((d, photos));
            submittedAs.add(ownerId);
            final next = answers.isEmpty ? saved(1) : answers.removeAt(0);
            if (next is MyReport) return next;
            throw next;
          },
        );

    setUp(() {
      submitted = [];
      submittedAs = [];
      user = 1;
      answers = [];
      online = StreamController<void>.broadcast();
      now = DateTime(2026, 12, 19, 9);
    });
    tearDown(() => online.close());

    test('sent: the server has it, so it leaves the phone', () async {
      final s = sender();
      final sent = <int>[];
      s.onSent = (r) => sent.add(r.id);
      final result = await s.submitNew(draft('ref-1'), [photoA]);
      expect(result, isA<Sent>());
      expect(submitted.single.$2, [photoA]);
      expect(s.entries, isEmpty);
      expect(await Outbox(temp).list(), isEmpty);
      expect(sent, [1]);
    });

    test('no network: kept as "waiting", sent automatically when back online', () async {
      final s = sender();
      await s.start();
      answers.add(const NetworkException('offline'));
      final result = await s.submitNew(draft('ref-1'), [photoA]);

      expect(result, isA<NotSent>());
      expect(s.entries.single.state, OutboxState.waiting);
      expect(s.entries.single.problem, OutboxProblem.network);
      expect((await Outbox(temp).list()).single.id, 'ref-1'); // safe on disk

      online.add(null); // Wi-Fi or mobile data is back
      await pumpEventQueue();
      expect(s.isSending, isTrue); // the event itself started the retry
      await untilIdle(s);
      expect(s.entries, isEmpty);
      expect([for (final (d, _) in submitted) d.clientRef], ['ref-1', 'ref-1']); // same client_ref both times
      s.dispose();
    });

    test('reports left from a previous run are sent when the app starts', () async {
      await Outbox(temp).add(draft('from-yesterday'), [photoA], ownerId: 1);
      final s = sender();
      await s.start();
      expect(submitted.single.$1.clientRef, 'from-yesterday');
      expect(s.entries, isEmpty);
      s.dispose();
    });

    test('refused by the server (400): kept, NOT retried automatically, retried by the user', () async {
      final s = sender();
      await s.start();
      answers.add(const ValidationException(fieldErrors: {'photos': ['Upload a valid image.']}));
      await s.submitNew(draft('ref-1'), [photoA]);
      expect(s.entries.single.state, OutboxState.needsAttention);
      expect(s.entries.single.serverMessages, ['Upload a valid image.']);

      online.add(null);
      await pumpEventQueue();
      await untilIdle(s);
      expect(submitted, hasLength(1)); // not again by itself
      expect(s.entries, hasLength(1)); // and never thrown away

      await s.retryAll(); // the user's "Send now"
      expect(submitted, hasLength(2));
      expect(s.entries, isEmpty);
      s.dispose();
    });

    test('rate limited (429): waits as long as the server asks', () async {
      final s = sender();
      answers.add(const RateLimitedException(Duration(minutes: 20)));
      await s.submitNew(draft('ref-1'), []);
      expect(s.entries.single.problem, OutboxProblem.rateLimited);

      now = now.add(const Duration(minutes: 10));
      await s.sendWaiting();
      expect(submitted, hasLength(1)); // too early

      now = now.add(const Duration(minutes: 11));
      await s.sendWaiting();
      expect(submitted, hasLength(2));
      expect(s.entries, isEmpty);
    });

    test('login ended (401): kept until the user logs in again', () async {
      final s = sender();
      answers.add(const UnauthorizedException());
      await s.submitNew(draft('ref-1'), []);
      expect(s.entries.single.problem, OutboxProblem.needsLogin);
      expect(s.entries.single.state, OutboxState.waiting);
      await s.sendWaiting(); // after login the app calls this
      expect(s.entries, isEmpty);
    });

    test('server down: a pass stops at the first network failure and keeps everything', () async {
      final s = sender();
      final outbox = Outbox(temp);
      await outbox.add(draft('a'), [], ownerId: 1, now: DateTime(2026, 12, 19, 8));
      await outbox.add(draft('b'), [], ownerId: 1, now: DateTime(2026, 12, 19, 8, 1));
      answers.addAll([const NetworkException(), const NetworkException()]);
      await s.start();
      expect(submitted, hasLength(1)); // did not hammer the network with b too
      expect([for (final e in s.entries) e.id], ['a', 'b']);
      expect(s.entries.first.attempts, 1);
      s.dispose();
    });

    test('the user can delete a waiting report', () async {
      final s = sender();
      answers.add(const NetworkException());
      await s.submitNew(draft('ref-1'), [photoA]);
      await s.discard('ref-1');
      expect(s.entries, isEmpty);
      expect(await Outbox(temp).list(), isEmpty);
    });

    test('a photo file that cannot be read keeps the report (needs attention) instead of losing it', () async {
      final s = sender();
      answers.add(const NetworkException());
      await s.submitNew(draft('ref-1'), [photoA]);
      await File('${temp.path}/ref-1/photo_0.jpg').delete();
      await s.retryAll();
      expect(s.entries.single.state, OutboxState.needsAttention);
    });
  });

  group('reports stay tied to the account that made them', () {
    late List<(String, int)> submitted; // (client_ref, account it was sent as)
    late List<Object> answers;
    int? user;

    OutboxSender sender() => OutboxSender(
          outbox: Outbox(temp),
          retryEvery: const Duration(days: 1),
          currentUserId: () => user,
          submitReport: (d, photos, {required ownerId}) async {
            submitted.add((d.clientRef, ownerId));
            final next = answers.isEmpty ? saved(1) : answers.removeAt(0);
            if (next is MyReport) return next;
            throw next;
          },
        );

    setUp(() {
      submitted = [];
      answers = [];
      user = 1;
    });

    test("never sent under another account; sent when the owner logs in again", () async {
      final s = sender();
      answers.add(const NetworkException());
      await s.submitNew(draft('ref-A'), [photoA]); // made by account 1, waiting
      expect(s.entries.single.ownerId, 1);

      user = null; // account 1 logs out and keeps it for later
      expect(s.entries, isEmpty); // nothing shown or counted while logged out
      await s.sendWaiting();
      await s.retryAll();

      user = 2; // someone else logs in on the same phone
      expect(s.entries, isEmpty); // they do not see account 1's report
      await s.sendWaiting(); // what the app does after a login
      await s.retryAll(); // their "Send now"
      expect(submitted, [('ref-A', 1)]); // only the first, failed try: nothing as account 2
      expect((await Outbox(temp).list()).single.ownerId, 1); // still on the phone, still account 1's

      user = 1; // the owner logs in again
      await s.sendWaiting();
      expect(submitted.last, ('ref-A', 1));
      expect(await Outbox(temp).list(), isEmpty);
    });

    test('also after an app restart: the owner is read back from the phone', () async {
      await Outbox(temp).add(draft('from-account-1'), [], ownerId: 1);
      user = 2;
      final s = sender();
      await s.start();
      expect(submitted, isEmpty);
      expect(s.entries, isEmpty);
      s.dispose();
    });

    test('a new report cannot be saved without a login', () async {
      user = null;
      expect(() => sender().submitNew(draft('x'), []), throwsStateError);
    });

    test("deleting on logout removes only the logged-in account's reports", () async {
      final outbox = Outbox(temp);
      await outbox.add(draft('mine-1'), [], ownerId: 1);
      await outbox.add(draft('mine-2'), [], ownerId: 1);
      await outbox.add(draft('theirs'), [], ownerId: 2);
      answers.addAll([const NetworkException(), const NetworkException()]);
      final s = sender();
      await s.start();
      expect([for (final e in s.entries) e.id], unorderedEquals(['mine-1', 'mine-2']));

      await s.discardMine();
      expect(s.entries, isEmpty);
      expect([for (final e in await Outbox(temp).list()) e.id], ['theirs']);
      s.dispose();
    });

    test('a report saved by an older app version (no owner) is shown so it can be deleted, but never sent', () async {
      final legacy = OutboxEntry(ownerId: null, draft: draft('old-app'), photoCount: 0, createdAt: DateTime(2026));
      await Directory('${temp.path}/old-app').create();
      await Outbox(temp).save(legacy);
      final s = sender();
      await s.start();
      await s.retryAll();
      expect(submitted, isEmpty);
      expect(s.entries.single.id, 'old-app');
      s.dispose();
    });
  });
}
