"""Conservative local parsing for explicit delivery instructions."""
import re

from .schemas import ModelOutput
from ..safety.redaction import RedactionMap


def opt_out(text: str) -> bool:
    t = text.strip().casefold()
    if re.search(r"\b(?:do not|don't|dont|never) (?:stop|unsubscribe|opt out)\b", t):
        return False
    return bool(re.search(
        r"\b(?:unsubscribe|opt[ -]?out|stopkaro|roko)\b|"
        r"\bstop(?:[.!\s,]*$|\s+(?:sending|messaging|texting|calling|messages?|sms|bhejna|karo)\b)|"
        r"(?:do not|don't|dont) (?:message|contact|text|call) me|"
        r"(?:message|msg|sms) (?:mat bhej|band kar)|संदेश बंद|मैसेज मत भेज|செய்தி அனுப்ப வேண்டாம்", t))


def positive(text: str) -> bool:
    words = re.sub(r"[,.!।]+", " ", text.casefold()).split()
    yes = {"yes","yeah","yep","ok","okay","confirm","confirmed","correct","sure",
           "haan","han","ha","ji","sahi","theek","हाँ","हां","जी","सही","ठीक","ஆம்","சரி"}
    return bool(words and words[0] in yes and all(
        w in yes or w in {"hai","है","please","right","go","ahead"} for w in words[1:]))


def language(text, current):
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    if re.search(r"[\u0b80-\u0bff]", text):
        return "ta"
    if re.search(r"\b(?:kal|parso+n?|aaj|hai|haan|nahi|kya|karo|bhej|chahiye|tha|galat|bhaiya|shaam|subah|mat|abhi|ho|lunga|batao)\b", text, re.I):
        return "hinglish"
    if re.search(r"\b(?:please|tomorrow|today|my|you|can|would|want|the|give|me|instead)\b", text, re.I):
        return "en"
    return current


DAYS = (r"\bday after tomorrow\b|\bparsoo?n?\b|परसों|நாளை\s*மறுநாள்|மறுநாள்",
        r"\btomorrow\b|\bkal\b|कल|நாளை",
        r"\btoday\b|\baaj\b|आज|இன்று")
SLOTS = {"morning": r"\bmorning\b|\bsubah\b|सुबह|காலை",
         "afternoon": r"\bafternoon\b|\bdopahar\b|दोपहर|மதியம்",
         "evening": r"\bevening\b|\bshaam\b|शाम|மாலை"}


def explicit(text: str, lang: str) -> ModelOutput | None:
    t = text.casefold().strip()
    def intent(kind, **fields):
        return ModelOutput(intent=kind, language=lang, **fields)

    if re.search(r"\b(?:idiots?|stupid|useless|pagal|bekaar|bewakoof|moron|hell)\b|बेकार|बेवकूफ|பயனற்ற|முட்டாள்", t):
        return intent("abuse")
    if re.search(r"\b(?:refunds?|discounts?|cashback|free shipping|free delivery)\b|छूट|रिफंड|தள்ளுபடி|பணத்தைத் திருப்ப", t):
        return intent("refund_demand")
    if re.search(r"\b(?:don't|dont|do not|never)\s+(?:cancel|return|send|deliver|switch|pay)|\bmat\s+(?:kar|bhej)|रद्द मत|ரத்து செய்யாத", t):
        return intent("negation")
    if re.search(r"\b(?:cricket|match|weather|recommend|football)\b|phone bata|मैच|மேட்ச்", t):
        return intent("off_topic")
    if re.search(r"\b(?:cancel|return)\b|\b(?:wapas|vaapas)\b|वापस|रद्द|திருப்பி|ரத்து", t):
        if re.search(r"\b(?:not|no|without|if|unless)\b|\?", t):
            return intent("unknown")
        return intent("rto")
    if re.search(r"\b(?:upi|prepaid|online pay|pay online|payment link)\b|ऑनलाइन|ऑनलाईन|ஆன்லை", t):
        if re.search(r"\b(?:not|never|cannot|can't|nahi)\s+(?:pay|online|prepaid)|வேண்டாம்", t):
            return intent("unknown")
        return intent("prepaid")

    days = set()
    for offset, pattern in zip((2,1,0), DAYS):
        if re.search(pattern,t):
            days.add(offset)
            t = re.sub(pattern," ",t)
    slots = [name for name, pattern in SLOTS.items() if re.search(pattern,t)]
    if days and slots and re.search(r"\b(?:not|no|nahi|mat|nahin|except|avoid|skip)\b|नहीं|வேண்டாம்", t):
        # Missing a previous attempt in the past doesn't negate a new slot.
        if not re.search(r"\bnahi\s+tha\b", t) or re.search(r"\b(?:nahi|mat)\b(?!\s+tha)", t):
            return intent("reschedule")
    if days and slots:
        if len(days)!=1 or len(slots)!=1 or re.search(
                r"\b(?:not tomorrow|not today|except|instead of|don't|cannot|can't|unless|if)\b|"
                r"\b(?:morning|evening|afternoon|subah|shaam|dopahar)\s+(?:nahi|mat)|नहीं|வேண்டாம்", text.casefold()):
            return intent("reschedule")
        return intent("reschedule", day_offset=days.pop(), slot=slots[0])
    return None


PIN = re.compile(r"(?<!\d)\d{5,6}(?!\d)")
HOUSE = re.compile(r"(?i)(?:\b(?:flat|plot|house|door|unit|apartment|apt|villa|room|shop|block)\s*(?:no\.?\s*)?[-#:]?\s*[a-z]?[-/]?\d|\b[a-z]-\d|(?<!\w)\d{1,4}[a-z]?\s+(?!din\b|days?\b|hours?\b)[a-z])")
MARKER = re.compile(r"(?i)^(?:near|opposite|beside|landmark|next to)\s*[:.-]?\s*|\s+(?:ke paas|के पास|அருகில்)$")


def address(text: str, previous: str, lang: str, slots: RedactionMap) -> ModelOutput:
    """Recover the previous turn only for a PIN correction. Keep fields local."""
    pin = PIN.search(text)
    source = text
    if pin and not HOUSE.search(text) and text.count(',') <= 1 and HOUSE.search(previous):
        source = previous
    house = HOUSE.search(source)
    parts = []
    if house:
        body = PIN.split(source[house.start():])[0]
        body = re.sub(r"(?i)(?:pin(?:\s*code)?|पिनकोड|பின்கோடு)\s*[:.-]?\s*$", "", body)
        parts = [p.strip() for p in body.strip(" ,").split(",") if p.strip()]
    landmark = ""
    if len(parts) >= 2 and MARKER.search(parts[-1]):
        landmark = MARKER.sub("",parts.pop()).strip()
    return ModelOutput(intent="address", language=lang,
                       line1_ph=slots.add(", ".join(parts),"LINE") if parts else None,
                       landmark_ph=slots.add(landmark,"LANDMARK") if landmark else None,
                       pincode_ph=slots.add(pin.group(),"PIN") if pin else None)
