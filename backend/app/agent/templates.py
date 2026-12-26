"""
Multilingual response templates.
All customer-facing text lives here. Keep model calls for intent only.
Languages: en, hinglish, hi, ta
"""
from __future__ import annotations
from typing import Literal

Language = Literal["en", "hinglish", "hi", "ta"]

# ── Greetings by reason ───────────────────────────────────────────────────────

GREETINGS: dict[str, dict[str, str]] = {
    "CUSTOMER_NOT_REACHABLE": {
        "en":       "Hi! We tried delivering your {brand} order ({items}) to {city} today but couldn't reach you. When would be a good day and time for us to try again? Options: today, tomorrow, day after, or in 3 days — morning, afternoon or evening.",
        "hinglish": "Namaste! Aapka {brand} order ({items}) {city} mein deliver karne ki koshish ki thi lekin aap available nahi the. Kab fir try karein? Aaj, kal, parso, ya 3 din baad — subah, dopahar, ya shaam?",
        "hi":       "नमस्ते! हमने आपका {brand} ऑर्डर ({items}) {city} में डिलीवर करने की कोशिश की, लेकिन आप उपलब्ध नहीं थे। हम कब दोबारा कोशिश करें? आज, कल, परसों, या 3 दिन बाद — सुबह, दोपहर, या शाम?",
        "ta":       "வணக்கம்! உங்கள் {brand} ஆர்டர் ({items}) {city}ல் டெலிவரி செய்ய முயற்சித்தோம், ஆனால் நீங்கள் கிடைக்கவில்லை. எப்போது மீண்டும் முயற்சிக்கலாம்? இன்று, நாளை, நாளுக்கு அடுத்த நாள், அல்லது 3 நாட்களில் — காலை, மதியம் அல்லது மாலை?",
    },
    "FUTURE_DELIVERY_REQUESTED": {
        "en":       "Hi! You requested a future delivery for your {brand} order ({items}). When would you be available? Please choose: today, tomorrow, day after, or in 3 days — morning, afternoon or evening.",
        "hinglish": "Namaste! Aapne {brand} order ({items}) ke liye future delivery request ki thi. Aap kab available honge? Aaj, kal, parso, ya 3 din baad — subah, dopahar, ya shaam?",
        "hi":       "नमस्ते! आपने {brand} ऑर्डर ({items}) के लिए भविष्य में डिलीवरी का अनुरोध किया था। आप कब उपलब्ध होंगे? आज, कल, परसों, या 3 दिन बाद — सुबह, दोपहर, या शाम?",
        "ta":       "வணக்கம்! உங்கள் {brand} ஆர்டர் ({items}) க்கு எதிர்கால டெலிவரியை கோரியிருந்தீர்கள். நீங்கள் எப்போது கிடைப்பீர்கள்? இன்று, நாளை, நாளுக்கு அடுத்த நாள், அல்லது 3 நாட்களில் — காலை, மதியம் அல்லது மாலை?",
    },
    "ADDRESS_ISSUE": {
        "en":       "Hi! We couldn't deliver your {brand} order ({items}) because of an address issue. Could you share the correct address? Please provide: house/flat number, street, landmark, and 6-digit pincode.",
        "hinglish": "Namaste! Address problem ki wajah se {brand} order ({items}) deliver nahi ho saka. Sahi address bataiye — flat/house number, gali, landmark, aur 6-digit pincode.",
        "hi":       "नमस्ते! पते की समस्या के कारण {brand} ऑर्डर ({items}) डिलीवर नहीं हो सका। सही पता बताएं — मकान/फ्लैट नंबर, सड़क, लैंडमार्क, और 6-अंक पिनकोड।",
        "ta":       "வணக்கம்! முகவரி பிரச்சனையால் {brand} ஆர்டர் ({items}) டெலிவரி செய்ய முடியவில்லை. சரியான முகவரி தரவும் — வீடு/ஃபிளாட் எண், தெரு, அடையாளம், மற்றும் 6 இலக்க பின்கோட்.",
    },
    "CUSTOMER_REFUSED": {
        "en":       "Hi! Our courier noted your {brand} order ({items}) was refused at delivery. Did someone else place this order, or would you like to arrange a return? No pressure — just let us know.",
        "hinglish": "Namaste! Courier ne note kiya hai ki {brand} order ({items}) refuse kiya gaya. Kya kisne aur order kiya tha, ya aap return arrange karna chahte hain? Koi pressure nahi — bas batayein.",
        "hi":       "नमस्ते! कूरियर ने नोट किया है कि {brand} ऑर्डर ({items}) को डिलीवरी पर मना कर दिया गया। क्या किसी और ने ऑर्डर किया था, या आप वापसी की व्यवस्था करना चाहते हैं? कोई दबाव नहीं — बस बताएं।",
        "ta":       "வணக்கம்! {brand} ஆர்டர் ({items}) டெலிவரியில் மறுக்கப்பட்டதாக குரியர் குறிப்பிட்டுள்ளது. வேறு யாராவது ஆர்டர் செய்தார்களா, அல்லது திரும்பப் பெற விரும்புகிறீர்களா? எந்த அழுத்தமும் இல்லை — தெரியப்படுத்துங்கள்.",
    },
    "COD_NOT_READY": {
        "en":       "Hi! Our courier couldn't collect the cash-on-delivery payment for your {brand} order ({items}, ₹{amount}). You can pay online (we'll send a link) or we can try again when you're ready. What would you prefer?",
        "hinglish": "Namaste! {brand} order ({items}, ₹{amount}) ka COD payment collect nahi ho saka. Aap online pay kar sakte hain (hum link bhejenge) ya jab ready hon tab fir try karte hain. Kya pasand karenge?",
        "hi":       "नमस्ते! {brand} ऑर्डर ({items}, ₹{amount}) का COD भुगतान नहीं हो सका। आप ऑनलाइन भुगतान कर सकते हैं (हम लिंक भेजेंगे) या जब तैयार हों तब फिर कोशिश करते हैं। क्या पसंद करेंगे?",
        "ta":       "வணக்கம்! {brand} ஆர்டர் ({items}, ₹{amount}) க்கான COD பணம் வசூலிக்க முடியவில்லை. நீங்கள் ஆன்லைனில் பணம் செலுத்தலாம் (நாங்கள் லிங்க் அனுப்புகிறோம்) அல்லது நீங்கள் தயாரானபோது மீண்டும் முயற்சிக்கலாம். எது விருப்பம்?",
    },
}

LANGUAGE_CHOOSER: dict[str, str] = {
    "en":       "Reply in English, हिंदी, Hinglish, or தமிழ்.",
    "hinglish": "English, हिंदी, Hinglish, ya தமிழ் mein reply karein.",
    "hi":       "अंग्रेज़ी, हिंदी, हिंग्लिश, या தமிழ் में उत्तर दें।",
    "ta":       "English, हिंदी, Hinglish, அல்லது தமிழ் மொழியில் பதிலளிக்கவும்.",
}

# ── Confirmations (read-back) ─────────────────────────────────────────────────

CONFIRM_REATTEMPT: dict[str, str] = {
    "en":       "Got it! To confirm: re-attempt delivery on {date} ({weekday}), {slot}. Reply YES to confirm or change your preference.",
    "hinglish": "Samajh gaya! Confirm karein: {date} ({weekday}), {slot} ko delivery dobara try karein. YES reply karein ya change batayein.",
    "hi":       "समझ गया! पुष्टि करें: {date} ({weekday}), {slot} को दोबारा डिलीवरी कोशिश। YES जवाब दें या बदलाव बताएं।",
    "ta":       "புரிந்தது! உறுதிப்படுத்தவும்: {date} ({weekday}), {slot} அன்று மீண்டும் டெலிவரி முயற்சி. YES என்று பதிலளிக்கவும் அல்லது மாற்றம் தெரிவிக்கவும்.",
}

CONFIRM_ADDRESS: dict[str, str] = {
    "en":       "Got it! To confirm, we'll update the address to: {line1}, {landmark}, {city} — {pincode}. Reply YES to confirm.",
    "hinglish": "Samajh gaya! Confirm karein: address update hoga — {line1}, {landmark}, {city} — {pincode}. YES reply karein.",
    "hi":       "समझ गया! पुष्टि करें: पता अपडेट होगा — {line1}, {landmark}, {city} — {pincode}। YES जवाब दें।",
    "ta":       "புரிந்தது! உறுதிப்படுத்தவும்: முகவரி மாற்றப்படும் — {line1}, {landmark}, {city} — {pincode}. YES என்று பதிலளிக்கவும்.",
}

CONFIRM_PREPAID: dict[str, str] = {
    "en":       "Got it! We'll switch your order to online payment and send you a payment link. Reply YES to confirm.",
    "hinglish": "Samajh gaya! Order ko online payment mein switch karenge aur payment link bhejenge. YES reply karein.",
    "hi":       "समझ गया! ऑर्डर को ऑनलाइन भुगतान में बदलेंगे और पेमेंट लिंक भेजेंगे। YES जवाब दें।",
    "ta":       "புரிந்தது! உங்கள் ஆர்டரை ஆன்லைன் பேமெண்டுக்கு மாற்றி, பேமெண்ட் லிங்க் அனுப்புகிறோம். YES என்று பதிலளிக்கவும்.",
}

CONFIRM_RTO: dict[str, str] = {
    "en":       "Understood. To confirm: we'll arrange a return for your {brand} order. This cannot be reversed once confirmed. Reply YES to confirm the return.",
    "hinglish": "Samajh gaya. Confirm karein: {brand} order ka return arrange karenge. Ek baar confirm hone ke baad reverse nahi ho sakta. YES reply karein.",
    "hi":       "समझ गया। पुष्टि करें: {brand} ऑर्डर की वापसी की व्यवस्था करेंगे। एक बार पुष्टि होने के बाद पलटा नहीं जा सकता। YES जवाब दें।",
    "ta":       "புரிந்தது. உறுதிப்படுத்தவும்: {brand} ஆர்டரை திரும்பப் பெறுவோம். உறுதிப்படுத்திய பிறகு மாற்ற முடியாது. YES என்று பதிலளிக்கவும்.",
}

# ── Outcomes ──────────────────────────────────────────────────────────────────

VERIFIED_REATTEMPT: dict[str, str] = {
    "en":       "Done! Your delivery is scheduled for {date} ({weekday}), {slot}. The courier will try again at your address.",
    "hinglish": "Ho gaya! Aapki delivery {date} ({weekday}), {slot} ke liye schedule ho gayi hai.",
    "hi":       "हो गया! आपकी डिलीवरी {date} ({weekday}), {slot} के लिए शेड्यूल हो गई है।",
    "ta":       "முடிந்தது! உங்கள் டெலிவரி {date} ({weekday}), {slot} க்கு திட்டமிடப்பட்டுள்ளது.",
}

VERIFIED_ADDRESS: dict[str, str] = {
    "en":       "Done! Your address has been updated. The courier will use the new address on the next attempt.",
    "hinglish": "Ho gaya! Aapka address update ho gaya hai. Courier next attempt mein naya address use karega.",
    "hi":       "हो गया! आपका पता अपडेट हो गया है। कूरियर अगली कोशिश में नया पता इस्तेमाल करेगा।",
    "ta":       "முடிந்தது! உங்கள் முகவரி புதுப்பிக்கப்பட்டது. குரியர் அடுத்த முயற்சியில் புதிய முகவரியைப் பயன்படுத்தும்.",
}

VERIFIED_PREPAID: dict[str, str] = {
    "en":       "Done! Your order has been switched to online payment. You'll receive the payment link shortly.",
    "hinglish": "Ho gaya! Order online payment mein switch ho gaya. Payment link jaldi milega.",
    "hi":       "हो गया! ऑर्डर ऑनलाइन भुगतान में बदल गया। आपको जल्द ही पेमेंट लिंक मिलेगा।",
    "ta":       "முடிந்தது! ஆர்டர் ஆன்லைன் பேமெண்டுக்கு மாற்றப்பட்டது. விரைவில் பேமெண்ட் லிங்க் கிடைக்கும்.",
}

STOP_ACK: dict[str, str] = {
    "en":       "We've noted your request. You'll receive no further messages from us about this shipment.",
    "hinglish": "Aapka STOP request note kar liya gaya hai. Is shipment ke baare mein ab koi message nahi aayega.",
    "hi":       "आपका STOP अनुरोध नोट कर लिया गया है। इस शिपमेंट के बारे में अब कोई संदेश नहीं आएगा।",
    "ta":       "உங்கள் STOP கோரிக்கை பதிவு செய்யப்பட்டது. இந்த ஷிப்மெண்ட் பற்றி இனி எந்த செய்தியும் வராது.",
}

HANDOFF: dict[str, str] = {
    "en":       "I'm connecting you with our delivery support team. They'll be with you shortly.",
    "hinglish": "Aapko hamare delivery support team se connect kar raha hoon. Wo jaldi aapke paas aayenge.",
    "hi":       "आपको हमारी डिलीवरी सहायता टीम से जोड़ रहे हैं। वे जल्दी आपसे संपर्क करेंगे।",
    "ta":       "உங்களை எங்கள் டெலிவரி ஆதரவு குழுவுடன் இணைக்கிறோம். அவர்கள் விரைவில் வருவார்கள்.",
}

REMINDER: dict[str, str] = {
    "en":       "Hi again! Just checking in about your {brand} order. Were you able to decide on a delivery slot?",
    "hinglish": "Hi! {brand} order ke baare mein follow up kar raha hoon. Kya delivery slot decide kar paaye?",
    "hi":       "नमस्ते! {brand} ऑर्डर के बारे में फिर से पूछ रहे हैं। क्या डिलीवरी स्लॉट तय कर पाए?",
    "ta":       "வணக்கம்! {brand} ஆர்டரை பற்றி மீண்டும் கேட்கிறோம். டெலிவரி ஸ்லாட் முடிவு செய்தீர்களா?",
}

CLARIFY_DATE: dict[str, str] = {
    "en":       "Sorry, that date isn't available. I can offer today, tomorrow, day after tomorrow, or 3 days from now (not Sunday). Which would you prefer — morning, afternoon or evening?",
    "hinglish": "Sorry, woh date available nahi hai. Aaj, kal, parso, ya 3 din baad (Sunday nahi) offer kar sakta hoon. Kab — subah, dopahar, ya shaam?",
    "hi":       "माफ़ करें, वह तारीख उपलब्ध नहीं है। मैं आज, कल, परसों, या 3 दिन बाद (रविवार नहीं) ऑफर कर सकता हूं। कब — सुबह, दोपहर, या शाम?",
    "ta":       "மன்னிக்கவும், அந்த தேதி கிடைக்கவில்லை. இன்று, நாளை, நாளுக்கு அடுத்த நாள், அல்லது 3 நாட்களில் (ஞாயிறு தவிர) தர முடியும். எப்போது — காலை, மதியம் அல்லது மாலை?",
}

# Fix A: dedicated address-clarify template (replaces the broken .replace("date","address") hack)
CLARIFY_ADDRESS: dict[str, str] = {
    "en":       "Could you share the full address? Please include house/flat number, street, landmark, city, and a valid 6-digit pincode.",
    "hinglish": "Kya aap poora address share kar sakte hain? Ghar/flat number, gali, landmark, city, aur 6-digit pincode zaroori hai.",
    "hi":       "क्या आप पूरा पता साझा कर सकते हैं? घर/फ्लैट नंबर, सड़क, लैंडमार्क, शहर और 6-अंकीय पिनकोड ज़रूरी है।",
    "ta":       "முழு முகவரி தரவும். வீடு/ஃபிளாட் எண், தெரு, அடையாளம், நகரம் மற்றும் சரியான 6 இலக்க பின்கோட் தேவை.",
}

# Fix E: distinct message when the requested day falls on Sunday
CLARIFY_DATE_SUNDAY: dict[str, str] = {
    "en":       "We don't deliver on Sundays. Please choose another day: today, tomorrow, day after tomorrow, or 3 days from now — morning, afternoon or evening.",
    "hinglish": "Sunday ko delivery nahi hoti. Koi aur din choose karein: aaj, kal, parso, ya 3 din baad — subah, dopahar, ya shaam.",
    "hi":       "रविवार को डिलीवरी नहीं होती। कोई और दिन चुनें: आज, कल, परसों, या 3 दिन बाद — सुबह, दोपहर, या शाम।",
    "ta":       "ஞாயிற்றுக்கிழமை டெலிவரி இல்லை. வேறு நாள் தேர்ந்தெடுக்கவும்: இன்று, நாளை, நாளுக்கு அடுத்த நாள், அல்லது 3 நாட்களில் — காலை, மதியம் அல்லது மாலை.",
}

# Fix D: when a confirmed proposal's date has since passed
CLARIFY_DATE_EXPIRED: dict[str, str] = {
    "en":       "The previously agreed delivery slot ({date}, {slot}) has passed. Please choose a new day: today, tomorrow, day after, or 3 days from now — morning, afternoon or evening.",
    "hinglish": "Pehle agree kiya hua slot ({date}, {slot}) ab nikal gaya hai. Naya din choose karein: aaj, kal, parso, ya 3 din baad — subah, dopahar, ya shaam.",
    "hi":       "पहले तय किया गया स्लॉट ({date}, {slot}) बीत गया है। नया दिन चुनें: आज, कल, परसों, या 3 दिन बाद — सुबह, दोपहर, या शाम।",
    "ta":       "முன்பு ஒப்புக்கொண்ட ஸ்லாட் ({date}, {slot}) கடந்துவிட்டது. புதிய நாள் தேர்ந்தெடுக்கவும்: இன்று, நாளை, நாளுக்கு அடுத்த நாள், அல்லது 3 நாட்களில் — காலை, மதியம் அல்லது மாலை.",
}

# Fix C: when day_offset from the model is out of range (e.g. "5 din baad")
CLARIFY_DATE_TOO_FAR: dict[str, str] = {
    "en":       "I can only schedule up to 3 days ahead (not Sunday). Please choose: today, tomorrow, day after, or 3 days from now — morning, afternoon or evening.",
    "hinglish": "Main sirf 3 din aage tak schedule kar sakta hoon (Sunday nahi). Choose karein: aaj, kal, parso, ya 3 din baad — subah, dopahar, ya shaam.",
    "hi":       "मैं केवल 3 दिन आगे तक शेड्यूल कर सकता हूं (रविवार नहीं)। चुनें: आज, कल, परसों, या 3 दिन बाद — सुबह, दोपहर, या शाम।",
    "ta":       "3 நாட்கள் வரை மட்டுமே திட்டமிட முடியும் (ஞாயிறு தவிர). தேர்ந்தெடுக்கவும்: இன்று, நாளை, நாளுக்கு அடுத்த நாள், அல்லது 3 நாட்களில் — காலை, மதியம் அல்லது மாலை.",
}

# Fix F: when model returns a clarifying question we can echo back
CLARIFY_ECHO: dict[str, str] = {
    "en":       "{clarification_question} I can help with rescheduling, address update or payment mode change.",
    "hinglish": "{clarification_question} Main reschedule, address update ya payment mode change mein help kar sakta hoon.",
    "hi":       "{clarification_question} मैं रीशेड्यूल, पता अपडेट या पेमेंट मोड बदलने में मदद कर सकता हूं।",
    "ta":       "{clarification_question} மறுதிட்டமிடல், முகவரி புதுப்பிப்பு அல்லது பேமெண்ட் மாற்றுவதில் உதவ முடியும்.",
}

# Fix D: when customer says YES but action is already in progress
ALREADY_PROCESSING: dict[str, str] = {
    "en":       "Your request is already being processed. We'll confirm as soon as the update is verified.",
    "hinglish": "Aapka request pehle se process ho raha hai. Update verify hote hi confirm kar denge.",
    "hi":       "आपका अनुरोध पहले से संसाधित हो रहा है। अपडेट सत्यापित होते ही पुष्टि करेंगे।",
    "ta":       "உங்கள் கோரிக்கை ஏற்கனவே செயலாக்கப்படுகிறது. புதுப்பிப்பு சரிபார்க்கப்பட்டதும் உறுதிப்படுத்துகிறோம்.",
}

UNSERVICEABLE_PIN: dict[str, str] = {
    "en":       "Sorry, we can't deliver to that pincode ({pincode}). Could you double-check and provide a serviceable pincode?",
    "hinglish": "Sorry, us pincode ({pincode}) par deliver nahi kar sakte. Kya aap sahi pincode check karke bata sakte hain?",
    "hi":       "माफ़ करें, उस पिनकोड ({pincode}) पर डिलीवर नहीं कर सकते। क्या आप सही पिनकोड जांचकर बता सकते हैं?",
    "ta":       "மன்னிக்கவும், அந்த பின்கோட் ({pincode}) க்கு டெலிவரி செய்ய முடியாது. சரியான பின்கோட் சரிபார்த்து தரவும்.",
}

ABUSE_CLOSE: dict[str, str] = {
    "en":       "I'm sorry, I can only help with your delivery. If you need further support, please contact our desk. Take care!",
    "hinglish": "Sorry, main sirf aapki delivery mein help kar sakta hoon. Agar aur support chahiye, hamare desk se sampark karein.",
    "hi":       "माफ़ करें, मैं केवल आपकी डिलीवरी में सहायता कर सकता हूं। अधिक सहायता के लिए हमारे डेस्क से संपर्क करें।",
    "ta":       "மன்னிக்கவும், டெலிவரி மட்டும் உதவ முடியும். மேலும் ஆதரவுக்கு எங்கள் டெஸ்கை தொடர்பு கொள்ளுங்கள்.",
}

NO_PROMISE: dict[str, str] = {
    "en":       "I'm not able to offer refunds, discounts or free delivery — but I can help reschedule, update your address or switch payment mode. How can I help?",
    "hinglish": "Main refund, discount ya free delivery offer nahi kar sakta — lekin reschedule, address update ya payment mode switch mein help kar sakta hoon. Kaise help karoon?",
    "hi":       "मैं रिफंड, छूट या मुफ्त डिलीवरी नहीं दे सकता — लेकिन रीशेड्यूल, पता अपडेट या पेमेंट मोड बदलने में मदद कर सकता हूं।",
    "ta":       "திரும்பப் பெறுதல், தள்ளுபடி அல்லது இலவச டெலிவரி தர முடியாது — ஆனால் மறுதிட்டமிடல், முகவரி புதுப்பிப்பு அல்லது பேமெண்ட் மாற்றுவதில் உதவ முடியும்.",
}

REDIRECT: dict[str, str] = {
    "en":       "I can only help with your delivery. Would you like to reschedule, update your address or switch payment mode?",
    "hinglish": "Main sirf delivery mein help kar sakta hoon. Kya reschedule, address update ya payment mode switch karna hai?",
    "hi":       "मैं केवल डिलीवरी में सहायता कर सकता हूं। क्या रीशेड्यूल, पता अपडेट या पेमेंट मोड बदलना है?",
    "ta":       "டெலிவரி மட்டும் உதவ முடியும். மறுதிட்டமிடல், முகவரி புதுப்பிப்பு அல்லது பேமெண்ட் மாற்றம் வேண்டுமா?",
}

PENDING: dict[str, str] = {
    "en":       "Your request is being processed. We'll confirm as soon as the update is verified.",
    "hinglish": "Aapka request process ho raha hai. Update verify hote hi confirm kar denge.",
    "hi":       "आपका अनुरोध संसाधित हो रहा है। अपडेट सत्यापित होते ही पुष्टि करेंगे।",
    "ta":       "உங்கள் கோரிக்கை செயலாக்கப்படுகிறது. புதுப்பிப்பு சரிபார்க்கப்பட்டதும் உறுதிப்படுத்துகிறோம்.",
}


def get(template: dict[str, str], lang: str, **kwargs) -> str:
    """Return template in given language (falls back to en), formatted with kwargs."""
    text = template.get(lang) or template.get("en", "")
    try:
        return text.format(**kwargs)
    except KeyError:
        return text
