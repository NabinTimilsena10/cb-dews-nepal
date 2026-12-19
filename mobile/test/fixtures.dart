/// Sample API data for tests, copied from the shape of GET /api/alerts/active/.
/// SIMULATED demo data only: not a real alert.
Map<String, dynamic> simulatedAlertJson() => {
      'id': 1,
      'title_en': '[DEMO - NOT REAL] Flood alert for Demo Ward A',
      'title_ne': '[डेमो - वास्तविक होइन] डेमो वडा A का लागि बाढी चेतावनी',
      'message_en': 'This is a SIMULATED alert used to test the system.',
      'message_ne': 'यो प्रणाली परीक्षणका लागि बनाइएको नक्कली (SIMULATED) चेतावनी हो।',
      'instructions_en': 'No action is needed.',
      'instructions_ne': 'केही गर्नु पर्दैन।',
      'hazard': 'FLOOD',
      'severity': 'MODERATE',
      'source_type': 'SIMULATED',
      'source_name': 'CB-DEWS demo data (simulated)',
      'source_url': '',
      'wards': [1, 2],
      'published_at': '2026-12-18T21:22:10.112708+05:45',
      'expires_at': '2026-12-19T21:22:10.100854+05:45',
      'supersedes': null,
      'is_active': true,
    };
