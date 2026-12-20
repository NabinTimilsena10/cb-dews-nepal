# UAT questionnaire – System Usability Scale (SUS) + 3 open questions

Ready to paste into Google Forms. Each numbered block is one question.

**About the SUS.** The 10 English statements are the standard SUS (Brooke, 1996). Keep the
wording and the order: odd statements are positive and even ones negative, and the score
depends on that. The Nepali lines are this project's own translation, not a published
validated Nepali SUS. Have a second Nepali speaker check them before use, and say so in the
report (for example: "SUS translated into Nepali by the researcher and checked by …").

## Form settings

- Title: `CB-DEWS Nepal – user test questionnaire / प्रयोगकर्ता परीक्षण प्रश्नावली`
- Description: `Practice test of a student prototype. Please answer about the system you just used. There are no right or wrong answers. Do not write your name. / विद्यार्थी प्रोटोटाइपको अभ्यास परीक्षण। भर्खरै प्रयोग गर्नुभएको प्रणालीबारे उत्तर दिनुहोस्। कुनै उत्तर सही वा गलत हुँदैन। आफ्नो नाम नलेख्नुहोस्।`
- Settings: **do not** collect email addresses; turn off "Limit to 1 response" (that needs a Google sign-in); not a quiz.
- SUS questions 1–10: type **Linear scale**, 1 to 5, required.
  - Label for 1: `Strongly disagree / पूर्ण असहमत`
  - Label for 5: `Strongly agree / पूर्ण सहमत`
  - Put this line in the description of the SUS section: `1 = Strongly disagree / पूर्ण असहमत · 2 = Disagree / असहमत · 3 = Neutral / न सहमत न असहमत · 4 = Agree / सहमत · 5 = Strongly agree / पूर्ण सहमत`

## Section 1 – filled in by the facilitator

A. `Participant code / सहभागी कोड` — Short answer, required. Validation: regular expression `^P\d{2}$` ("P01").

B. `Role / भूमिका` — Multiple choice, required:
- `Citizen (app and website) / नागरिक (एप र वेबसाइट)`
- `Officer (dashboard) / अधिकारी (ड्यासबोर्ड)`

C. `Age group / उमेर समूह` — Multiple choice, required: `18–29` · `30–44` · `45–59` · `60+`

D. `Language of this form / यो फारमको भाषा` — Multiple choice: `Nepali / नेपाली` · `English` · `Both / दुवै`

## Section 2 – System Usability Scale (Linear scale 1–5, required)

1. `I think that I would like to use this system frequently. / मलाई लाग्छ, म यो प्रणाली बारम्बार प्रयोग गर्न चाहन्छु।`
2. `I found the system unnecessarily complex. / मलाई यो प्रणाली अनावश्यक रूपमा जटिल लाग्यो।`
3. `I thought the system was easy to use. / मलाई यो प्रणाली प्रयोग गर्न सजिलो लाग्यो।`
4. `I think that I would need the support of a technical person to be able to use this system. / मलाई लाग्छ, यो प्रणाली प्रयोग गर्न मलाई प्राविधिक व्यक्तिको सहयोग चाहिन्छ।`
5. `I found the various functions in this system were well integrated. / मलाई यो प्रणालीका विभिन्न सुविधाहरू एकआपसमा राम्ररी मिलेका लागे।`
6. `I thought there was too much inconsistency in this system. / मलाई यो प्रणालीमा धेरै असङ्गति (एकरूपताको कमी) लाग्यो।`
7. `I would imagine that most people would learn to use this system very quickly. / मलाई लाग्छ, धेरैजसो मानिसले यो प्रणाली प्रयोग गर्न निकै छिटो सिक्नेछन्।`
8. `I found the system very cumbersome to use. / मलाई यो प्रणाली प्रयोग गर्न निकै झन्झटिलो लाग्यो।`
9. `I felt very confident using the system. / यो प्रणाली प्रयोग गर्दा म धेरै आत्मविश्वासी थिएँ।`
10. `I needed to learn a lot of things before I could get going with this system. / यो प्रणाली प्रयोग गर्न थाल्नुअघि मैले धेरै कुरा सिक्नुपर्‍यो।`

## Section 3 – Open questions (Paragraph, optional)

11. `What did you like most about the system? / तपाईंलाई यो प्रणालीमा सबैभन्दा मन परेको कुरा के हो?`
12. `What was the most difficult or confusing part? / सबैभन्दा गाह्रो वा अलमलमा पार्ने भाग कुन थियो?`
13. `What one change would make it more useful for you or your community? / तपाईं वा तपाईंको समुदायका लागि यसलाई अझ उपयोगी बनाउन कुन एउटा परिवर्तन गर्नुपर्छ?`

## Scoring (after downloading the answers as CSV)

For each participant: odd items (1, 3, 5, 7, 9) give *answer − 1*, even items (2, 4, 6, 8, 10)
give *5 − answer*. Add the ten values and multiply by 2.5. The SUS score is 0–100. It is
not a percentage.

Google Sheets, with the ten answers in columns E to N of row 2:

```
=2.5*((E2-1)+(5-F2)+(G2-1)+(5-H2)+(I2-1)+(5-J2)+(K2-1)+(5-L2)+(M2-1)+(5-N2))
```

If an answer is missing, leave that participant's SUS score out and report it. Do not guess a value.
