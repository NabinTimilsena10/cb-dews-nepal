import 'package:cb_dews_nepal/core/language.dart';
import 'package:cb_dews_nepal/core/nepal_time.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test('converts UTC to Nepal time (UTC+5:45) in English', () {
    expect(formatNepalTime(DateTime.utc(2026, 12, 19, 15, 37), AppLanguage.en),
        '19 Dec 2026, 21:22 NPT');
  });

  test('crosses midnight correctly', () {
    // 20:30 UTC on 31 Dec is 02:15 on 1 Jan in Nepal.
    expect(formatNepalTime(DateTime.utc(2026, 12, 31, 20, 30), AppLanguage.en),
        '1 Jan 2027, 02:15 NPT');
  });

  test('uses Nepali month names and digits in Nepali', () {
    expect(formatNepalTime(DateTime.utc(2026, 12, 19, 15, 37), AppLanguage.ne),
        '१९ डिसेम्बर २०२६, २१:२२ (नेपाल समय)');
  });
}
