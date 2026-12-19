import 'language.dart';

/// Nepal Standard Time is always UTC+5:45 (Nepal has no daylight saving).
/// We convert ourselves so the time is right even if the phone is set to another time zone.
const Duration nepalOffset = Duration(hours: 5, minutes: 45);

const _monthsEn = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];
const _monthsNe = [
  'जनवरी', 'फेब्रुअरी', 'मार्च', 'अप्रिल', 'मे', 'जुन',
  'जुलाई', 'अगस्ट', 'सेप्टेम्बर', 'अक्टोबर', 'नोभेम्बर', 'डिसेम्बर',
];

/// e.g. "19 Dec 2026, 21:22 NPT" or "१९ डिसेम्बर २०२६, २१:२२ (नेपाल समय)".
/// Dates are Gregorian (AD) for now; Bikram Sambat can be added later.
String formatNepalTime(DateTime time, AppLanguage language) {
  // Shift the UTC time by +5:45 and read the clock fields from the result.
  final t = time.toUtc().add(nepalOffset);
  final hh = t.hour.toString().padLeft(2, '0');
  final mm = t.minute.toString().padLeft(2, '0');
  final strings = AppStrings(language);
  if (language == AppLanguage.ne) {
    final day = strings.digits(t.day);
    final rest = strings.digits('${t.year}, $hh:$mm');
    return '$day ${_monthsNe[t.month - 1]} $rest (नेपाल समय)';
  }
  return '${t.day} ${_monthsEn[t.month - 1]} ${t.year}, $hh:$mm NPT';
}
