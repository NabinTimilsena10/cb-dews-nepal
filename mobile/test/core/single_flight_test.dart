import 'dart:async';

import 'package:cb_dews_nepal/core/single_flight.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('calls with the same key while running share one task', () async {
    final flight = SingleFlight<String>();
    final gate = Completer<void>();
    var runs = 0;
    Future<void> task() {
      runs++;
      return gate.future;
    }

    final a = flight.run('mine', task);
    final b = flight.run('mine', task);
    final c = flight.run('mine', task);

    expect(runs, 1);
    expect(identical(a, b) && identical(b, c), isTrue);
    gate.complete();
    await a;
    expect(flight.isRunning, isFalse);
  });

  test('after the task finishes, the next call runs it again', () async {
    final flight = SingleFlight<String>();
    var runs = 0;
    Future<void> task() async => runs++;

    await flight.run('mine', task);
    await flight.run('mine', task);

    expect(runs, 2);
  });

  test('a different key starts a new task even while one is running', () async {
    final flight = SingleFlight<String>();
    final gate = Completer<void>();
    final started = <String>[];

    final mine = flight.run('mine', () {
      started.add('mine');
      return gate.future;
    });
    final all = flight.run('all', () async => started.add('all'));

    expect(started, ['mine', 'all']);
    await all;
    gate.complete();
    await mine;
    expect(flight.isRunning, isFalse);
  });

  test('a failed task is not kept: the next call tries again', () async {
    final flight = SingleFlight<String>();
    var runs = 0;

    await expectLater(flight.run('mine', () async {
      runs++;
      throw StateError('offline');
    }), throwsStateError);
    await flight.run('mine', () async => runs++);

    expect(runs, 2);
  });
}
