/// Runs at most one task per key at a time.
///
/// If [run] is called while a task with the same key is still running, the caller
/// gets that task's Future instead of starting a second one. Used so that several
/// refresh triggers at once (push arrives, app resumes, notification tapped)
/// cause only one request to the server.
///
/// A call with a different key starts a new task (e.g. the user switched from
/// "My wards" to "All wards": the running request is for the wrong list).
class SingleFlight<K> {
  K? _key;
  Future<void>? _running;

  /// True while a task is running.
  bool get isRunning => _running != null;

  Future<void> run(K key, Future<void> Function() task) {
    final running = _running;
    if (running != null && _key == key) return running;

    late final Future<void> future;
    future = task().whenComplete(() {
      // Only clear if no newer task replaced this one meanwhile.
      if (identical(_running, future)) {
        _running = null;
        _key = null;
      }
    });
    _key = key;
    _running = future;
    return future;
  }
}
