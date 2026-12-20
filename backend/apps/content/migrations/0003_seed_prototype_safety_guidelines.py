"""Adds a short set of common flood and landslide safety guidance in English and Nepali.

PROTOTYPE CONTENT: written for this prototype from common public safety advice, NOT copied
from or checked against official material. It is marked is_prototype=True, so the admin,
the web and the app say so. Review it against official NDRRMA / Nepal Red Cross material,
then update the text and source and untick "prototype" in the admin.
"""
from django.db import migrations

SOURCE = "CB-DEWS prototype content (to be reviewed against official NDRRMA / Nepal Red Cross material)"

# (hazard, phase, order, title_en, title_ne, body_en, body_ne)
GUIDELINES = [
    (
        "GENERAL", "BEFORE", 10,
        "Prepare an emergency bag",
        "आपतकालीन झोला तयार राख्नुहोस्",
        "Keep drinking water, dry food, a torch with spare batteries, a first-aid kit, your regular "
        "medicines, a phone charger or power bank and copies of important documents in a waterproof "
        "bag that is easy to carry.",
        "पिउने पानी, सुख्खा खाना, थप ब्याट्रीसहितको टर्च, प्राथमिक उपचार सामग्री, नियमित औषधि, फोन "
        "चार्जर वा पावर बैंक र महत्वपूर्ण कागजातका प्रतिलिपि सजिलै बोक्न मिल्ने, पानी नछिर्ने झोलामा राख्नुहोस्।",
    ),
    (
        "GENERAL", "BEFORE", 20,
        "Make a family plan",
        "परिवारसँग योजना बनाउनुहोस्",
        "Agree where your family will meet if you are separated, learn the way to the nearest "
        "evacuation centre, and save emergency numbers in every family member's phone.",
        "छुट्टिएमा परिवार कहाँ भेट्ने भनेर पहिल्यै तय गर्नुहोस्, नजिकको सुरक्षित आश्रयस्थलसम्म जाने बाटो "
        "थाहा पाउनुहोस्, र परिवारका सबैको फोनमा आपतकालीन नम्बर राख्नुहोस्।",
    ),
    (
        "FLOOD", "BEFORE", 10,
        "Know your risk and your way out",
        "आफ्नो जोखिम र सुरक्षित बाटो चिन्नुहोस्",
        "Find out if your home is near a river or on low ground. Know the nearest safe higher place "
        "and the way to it, and follow warnings from DHM and local authorities during the monsoon.",
        "तपाईंको घर खोला नजिक वा होचो जमिनमा छ कि छैन थाहा पाउनुहोस्। नजिकको अग्लो सुरक्षित ठाउँ र "
        "त्यहाँ पुग्ने बाटो चिन्नुहोस्, र मनसुनमा DHM तथा स्थानीय निकायका चेतावनीमा ध्यान दिनुहोस्।",
    ),
    (
        "FLOOD", "BEFORE", 20,
        "Protect important things early",
        "महत्वपूर्ण सामान समयमै सुरक्षित गर्नुहोस्",
        "Keep documents, medicines and valuables in a high place or a waterproof bag. When heavy rain "
        "is forecast, move livestock and goods to higher ground early.",
        "कागजात, औषधि र बहुमूल्य सामान अग्लो ठाउँमा वा पानी नछिर्ने झोलामा राख्नुहोस्। भारी वर्षाको "
        "पूर्वानुमान भएमा पशुचौपाया र सामान समयमै अग्लो ठाउँमा सार्नुहोस्।",
    ),
    (
        "FLOOD", "DURING", 10,
        "Move to higher ground",
        "अग्लो ठाउँमा जानुहोस्",
        "If the water is rising or the authorities ask you to leave, go to higher ground or an "
        "evacuation centre straight away. Help children, older people and people with disabilities first.",
        "पानी बढ्दै छ वा अधिकारीले ठाउँ छोड्न भनेमा तुरुन्तै अग्लो ठाउँ वा सुरक्षित आश्रयस्थलमा "
        "जानुहोस्। बालबालिका, ज्येष्ठ नागरिक र अपाङ्गता भएका व्यक्तिलाई पहिले सहयोग गर्नुहोस्।",
    ),
    (
        "FLOOD", "DURING", 20,
        "Do not walk or drive through flood water",
        "बाढीको पानी हिँडेर वा गाडी चलाएर पार नगर्नुहोस्",
        "Even shallow, fast-moving water can knock you over or carry a vehicle away. Do not cross "
        "flooded roads, bridges or streams; wait, or find another way.",
        "कम गहिरो भए पनि तीव्र बहावको पानीले मानिसलाई लडाउन र सवारी साधन बगाउन सक्छ। डुबेको सडक, "
        "पुल वा खोला पार नगर्नुहोस्; पर्खनुहोस् वा अर्को बाटो खोज्नुहोस्।",
    ),
    (
        "FLOOD", "DURING", 30,
        "Keep away from electricity",
        "बिजुलीबाट टाढा रहनुहोस्",
        "If it is safe to do so, switch off the electricity at the main switch. Keep away from fallen "
        "power lines.",
        "सुरक्षित भएमा मेन स्विचबाट बिजुली बन्द गर्नुहोस्। झरेका बिजुलीका तारबाट टाढा रहनुहोस्।",
    ),
    (
        "FLOOD", "AFTER", 10,
        "Go back only when it is safe",
        "सुरक्षित भएपछि मात्र फर्कनुहोस्",
        "Return home only when the authorities say it is safe. Check walls and floors for damage "
        "before you go in.",
        "अधिकारीले सुरक्षित भनेपछि मात्र घर फर्कनुहोस्। भित्र पस्नुअघि भित्ता र भुइँमा क्षति भएको छ कि जाँच्नुहोस्।",
    ),
    (
        "FLOOD", "AFTER", 20,
        "Keep drinking water clean",
        "पिउने पानी सफा राख्नुहोस्",
        "Flood water can make wells and taps unsafe. Boil, filter or treat water before drinking, "
        "and wash your hands with soap.",
        "बाढीको पानीले इनार र धारा दूषित हुन सक्छ। पानी उमालेर, छानेर वा शुद्ध गरेर मात्र पिउनुहोस्, "
        "र साबुनपानीले हात धुनुहोस्।",
    ),
    (
        "LANDSLIDE", "BEFORE", 10,
        "Learn the warning signs",
        "पहिरोका संकेत चिन्नुहोस्",
        "Watch for new cracks in the ground or in walls, tilting trees or poles, springs that turn "
        "muddy or suddenly dry up. If you see them, tell your ward office and your neighbours.",
        "जमिन वा भित्तामा नयाँ चिरा, ढल्केका रूख वा पोल, मूलको पानी धमिलो हुनु वा अचानक सुक्नु जस्ता "
        "संकेतमा ध्यान दिनुहोस्। यस्तो देखेमा वडा कार्यालय र छिमेकीलाई खबर गर्नुहोस्।",
    ),
    (
        "LANDSLIDE", "BEFORE", 20,
        "Plan a safe place away from slopes",
        "भिरालो जमिनबाट टाढा सुरक्षित ठाउँ तय गर्नुहोस्",
        "Know a safe place away from steep slopes and stream channels, and plan to stay there when "
        "heavy rain goes on for a long time.",
        "भिरालो जमिन र खोल्सीबाट टाढा रहेको सुरक्षित ठाउँ पहिल्यै पहिचान गर्नुहोस्, र लामो समयसम्म "
        "भारी वर्षा भइरहँदा त्यहाँ बस्ने योजना बनाउनुहोस्।",
    ),
    (
        "LANDSLIDE", "DURING", 10,
        "Move out of the path of the slide",
        "पहिरोको बाटोबाट हट्नुहोस्",
        "If you hear rumbling or see earth, rocks or trees moving, move quickly to the side of the "
        "slide, not downhill, towards firm, higher ground.",
        "गड्गडाहट सुनेमा वा माटो, ढुङ्गा वा रूख सरेको देखेमा तुरुन्तै पहिरोको छेउतिर, तलतिर होइन, "
        "बलियो र अग्लो जमिनतर्फ जानुहोस्।",
    ),
    (
        "LANDSLIDE", "DURING", 20,
        "Be ready during heavy rain at night",
        "राति भारी वर्षा हुँदा तयार रहनुहोस्",
        "Landslides can happen at night while people sleep. If you live near a slope, keep a torch "
        "and your emergency bag ready, and move to your safe place early.",
        "मानिस सुतेको बेला राति पनि पहिरो जान सक्छ। भिरालो ठाउँ नजिक बस्नुहुन्छ भने टर्च र "
        "आपतकालीन झोला तयार राख्नुहोस्, र समयमै सुरक्षित ठाउँमा जानुहोस्।",
    ),
    (
        "LANDSLIDE", "AFTER", 10,
        "Keep away from the slide area",
        "पहिरो गएको ठाउँबाट टाढा रहनुहोस्",
        "More slides can follow. Stay away until the authorities say it is safe, and do not try to "
        "cross the debris.",
        "फेरि पहिरो जान सक्छ। अधिकारीले सुरक्षित नभनेसम्म त्यो ठाउँबाट टाढा रहनुहोस्, र पहिरोको "
        "थुप्रो पार गर्ने प्रयास नगर्नुहोस्।",
    ),
    (
        "LANDSLIDE", "AFTER", 20,
        "Report damage and check on others",
        "क्षतिको खबर गर्नुहोस् र अरूको अवस्था बुझ्नुहोस्",
        "Tell the ward office or emergency services about blocked roads, broken pipes or power lines "
        "and people who may be trapped. Check on your neighbours, especially older people.",
        "अवरुद्ध सडक, बिग्रेका पाइप वा बिजुलीका तार र पुरिएका हुन सक्ने व्यक्तिबारे वडा कार्यालय वा "
        "आपतकालीन सेवालाई खबर गर्नुहोस्। छिमेकी, विशेषगरी ज्येष्ठ नागरिकको अवस्था बुझ्नुहोस्।",
    ),
    (
        "HEAVY_RAIN", "DURING", 10,
        "Follow the rain warnings",
        "वर्षाका चेतावनी हेरिरहनुहोस्",
        "When heavy rain goes on for hours, check the alerts in this app and from DHM, keep away from "
        "rivers, streams and steep slopes, and be ready to move.",
        "धेरै घण्टासम्म भारी वर्षा भइरहेमा यो एप र DHM का चेतावनी हेर्नुहोस्, खोला, खोल्सी र भिरालो "
        "ठाउँबाट टाढा रहनुहोस्, र सर्न तयार रहनुहोस्।",
    ),
]


def add_guidelines(apps, schema_editor):
    SafetyGuideline = apps.get_model("content", "SafetyGuideline")
    for hazard, phase, order, title_en, title_ne, body_en, body_ne in GUIDELINES:
        SafetyGuideline.objects.get_or_create(
            hazard=hazard,
            phase=phase,
            title_en=title_en,
            defaults={
                "order": order,
                "title_ne": title_ne,
                "body_en": body_en,
                "body_ne": body_ne,
                "source_name": SOURCE,
                "source_url": "",
                "is_prototype": True,
            },
        )


def remove_guidelines(apps, schema_editor):
    SafetyGuideline = apps.get_model("content", "SafetyGuideline")
    SafetyGuideline.objects.filter(source_name=SOURCE, is_prototype=True).delete()


class Migration(migrations.Migration):
    dependencies = [("content", "0002_seed_national_emergency_numbers")]

    operations = [migrations.RunPython(add_guidelines, remove_guidelines)]
