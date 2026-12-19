import '../../core/language.dart';
import 'models/alert.dart';

/// Nepali and English words for severity, hazard and source.

String severityLabel(Severity s, AppLanguage l) {
  final ne = l == AppLanguage.ne;
  return switch (s) {
    Severity.low => ne ? 'न्यून' : 'Low',
    Severity.moderate => ne ? 'मध्यम' : 'Moderate',
    Severity.high => ne ? 'उच्च' : 'High',
    Severity.critical => ne ? 'अति गम्भीर' : 'Critical',
    Severity.unknown => ne ? 'अज्ञात' : 'Unknown',
  };
}

String hazardLabel(Hazard h, AppLanguage l) {
  final ne = l == AppLanguage.ne;
  return switch (h) {
    Hazard.flood => ne ? 'बाढी' : 'Flood',
    Hazard.landslide => ne ? 'पहिरो' : 'Landslide',
    Hazard.heavyRain => ne ? 'भारी वर्षा' : 'Heavy rain',
    Hazard.other => ne ? 'अन्य' : 'Other',
  };
}

String sourceLabel(SourceType s, AppLanguage l) {
  final ne = l == AppLanguage.ne;
  return switch (s) {
    SourceType.official => ne ? 'आधिकारिक' : 'Official',
    SourceType.admin => ne ? 'CB-DEWS कर्मचारीद्वारा जारी' : 'Issued by CB-DEWS staff',
    SourceType.autoThreshold =>
      ne ? 'स्वचालित (सीमा नाघेको), निकायबाट स्वीकृत' : 'Automatic (threshold), approved by authority',
    SourceType.community => ne ? 'समुदायको रिपोर्ट' : 'Community report',
    SourceType.simulated => ne ? 'डेमो – वास्तविक होइन' : 'DEMO – NOT REAL',
    SourceType.unknown => ne ? 'अज्ञात स्रोत' : 'Unknown source',
  };
}
