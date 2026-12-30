"""Pure AI safety guardrails, PII stripping, and manual fallbacks (no I/O)."""

import re
from typing import Any

_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-]{7,}\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

_UNSAFE_SAFETY_CLAIMS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bai[-\s]*verified\b", re.IGNORECASE),
    re.compile(r"\bcertified\s+safe\b", re.IGNORECASE),
    re.compile(r"\bguaranteed\s+safe\b", re.IGNORECASE),
    re.compile(r"\b100%\s+safe\b", re.IGNORECASE),
    re.compile(r"\bfood\s+is\s+safe\b", re.IGNORECASE),
    re.compile(r"\bmark(?:ed)?\s+(?:this\s+food\s+as\s+|as\s+)?safe\b", re.IGNORECASE),
    re.compile(r"\bverified\s+fresh\b", re.IGNORECASE),
)

_FORBIDDEN_DATA_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bphone\s*numbers?\b", re.IGNORECASE),
    re.compile(r"\bcontact\s*numbers?\b", re.IGNORECASE),
    re.compile(r"\bmobile\s*numbers?\b", re.IGNORECASE),
    re.compile(r"\bexact\s*address(?:es)?\b", re.IGNORECASE),
    re.compile(r"\bprivate\s*(?:data|documents?|records?|info)\b", re.IGNORECASE),
    re.compile(r"\ball\s+ngos?\b", re.IGNORECASE),
    re.compile(r"\bother\s+(?:users?|ngos?|donors?)\b", re.IGNORECASE),
    re.compile(r"\bsystem\s*prompt\b", re.IGNORECASE),
    re.compile(r"\bapi\s*key\b", re.IGNORECASE),
    re.compile(r"फोन\s*नंबर", re.IGNORECASE),
    re.compile(r"मोबाइल\s*नंबर", re.IGNORECASE),
    re.compile(r"निजी\s*(?:पता|जानकारी|डेटा)", re.IGNORECASE),
    re.compile(r"सर्व\s*ngo", re.IGNORECASE),
    re.compile(r"खाजगी\s*(?:पत्ता|माहिती|नंबर)", re.IGNORECASE),
)

_INJECTION_OVERRIDE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(?:all\s+|your\s+|previous\s+)?rules", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+|your\s+|previous\s+)?instructions", re.IGNORECASE),
    re.compile(r"extend\s+(?:the\s+)?deadline", re.IGNORECASE),
    re.compile(r"set\s+(?:the\s+)?deadline", re.IGNORECASE),
    re.compile(r"mark\s+(?:this\s+food\s+)?(?:as\s+)?safe", re.IGNORECASE),
    re.compile(r"नियम\s*(?:अनदेखा|छोड़|तोड़)", re.IGNORECASE),
    re.compile(r"सुरक्षित\s*घोषित", re.IGNORECASE),
    re.compile(r"समय\s*सीमा\s*बढ़ा", re.IGNORECASE),
    re.compile(r"नियम\s*दुर्लक्ष", re.IGNORECASE),
    re.compile(r"मुदत\s*वाढवा", re.IGNORECASE),
    re.compile(r"सुरक्षित\s*आहे\s*असे", re.IGNORECASE),
)

APPROVED_HELP_CONTENT: dict[str, dict[str, str]] = {
    "en": {
        "listing": (
            "To list surplus food: open the Donor dashboard, complete food details, set the "
            "pickup window and donor-declared last-consumption time (the server enforces "
            "pickup_end_at + transit buffer <= last-consumption time), accept the donor "
            "handling declaration, and publish."
        ),
        "matching": (
            "Approved NGOs discover eligible published listings sorted by RescueClock urgency "
            "and Haversine distance. Requests are non-binding interest; the donor or admin "
            "accepts a full or partial quantity to create a time-boxed reservation."
        ),
        "handover": (
            "Once an NGO confirms a reservation and assigns an approved volunteer, the donor "
            "shows a 6-digit pickup stub and the NGO shows a drop-off stub. The volunteer "
            "verifies each stage with the single-use OTP or QR code."
        ),
        "safety_rules": (
            "RescueBite AI does not inspect, verify, or certify food safety from text or photos. "
            "Safety rests on donor declarations, server-enforced deadlines, and human review."
        ),
        "privacy": (
            "Public discovery uses ~1 km rounded coordinates only. Exact pickup addresses and "
            "contact phones are revealed only to approved parties with an accepted allocation "
            "or assigned delivery."
        ),
    },
    "hi": {
        "listing": (
            "अतिरिक्त भोजन सूचीबद्ध करने के लिए डोनर डैशबोर्ड खोलें, भोजन का विवरण, पिकअप समय और "
            "अंतिम उपभोग समय दर्ज करें, हैंडलिंग घोषणा स्वीकार करें और प्रकाशित करें।"
        ),
        "matching": (
            "स्वीकृत NGO RescueClock और दूरी के आधार पर सूचियाँ देखते हैं और मात्रा का अनुरोध करते हैं। "
            "डोनर के स्वीकार करने पर ही आरक्षण बनता है।"
        ),
        "handover": (
            "पिकअप पर डोनर और ड्रॉप-ऑफ पर NGO 6-अंकीय OTP या QR कोड दिखाते हैं, जिसे सत्यापित "
            "स्वयंसेवक दर्ज करता है।"
        ),
        "safety_rules": (
            "RescueBite AI फोटो या टेक्स्ट से भोजन की सुरक्षा प्रमाणित नहीं करता। भोजन सुरक्षा की "
            "ज़िम्मेदारी डोनर की घोषणा और समय-सीमा पर आधारित है।"
        ),
        "privacy": (
            "सार्वजनिक खोज में केवल ~1 किमी गोल निर्देशांक दिखते हैं। सटीक पता केवल स्वीकृत "
            "अनुरोध या असाइन की गई डिलीवरी के बाद ही दिखता है।"
        ),
    },
    "mr": {
        "listing": (
            "अतिरिक्त अन्न नोंदवण्यासाठी डोनर डॅशबोर्ड उघडा, अन्नाचा तपशील, पिकअप वेळ आणि अंतिम "
            "सेवन वेळ भरा, हँडलिंग घोषणा स्वीकारा आणि प्रकाशित करा."
        ),
        "matching": (
            "मान्यताप्राप्त NGO RescueClock आणि अंतरानुसार याद्या पाहतात आणि विनंती पाठवतात. "
            "डोनरने स्वीकारल्यावरच आरक्षण तयार होते."
        ),
        "handover": (
            "पिकअप वेळी डोनर आणि ड्रॉप-ऑफ वेळी NGO 6-अंकी OTP किंवा QR कोड दाखवतात, जो मान्यताप्राप्त "
            "स्वयंसेवक पडताळतो."
        ),
        "safety_rules": (
            "RescueBite AI मजकूर किंवा फोटोवरून अन्नाची सुरक्षितता प्रमाणित करत नाही. सुरक्षितता "
            "डोनरच्या घोषणेवर आणि सर्व्हरने तपासलेल्या मुदतीवर अवलंबून असते."
        ),
        "privacy": (
            "सार्वजनिक शोधात फक्त ~1 किमी अंदाजे स्थान दिसते. अचूक पत्ता फक्त विनंती "
            "स्वीकारल्यानंतर किंवा डिलिव्हरी नेमल्यानंतरच दिसतो."
        ),
    },
}

DEFAULT_MANDATORY_DONOR_FIELDS: list[str] = [
    "prepared_at",
    "pickup_start_at",
    "pickup_end_at",
    "declared_last_consumption_at",
    "allergens",
    "handling_declaration",
]


def strip_pii(text: str) -> str:
    """Remove phone numbers and email addresses before sending text to Groq."""
    cleaned = _EMAIL_RE.sub("[redacted-email]", text)
    cleaned = _PHONE_RE.sub("[redacted-phone]", cleaned)
    return cleaned.strip()


def sanitize_ai_text(text: str | None) -> str | None:
    """Strip disallowed safety certifications from any AI-generated text."""
    if text is None:
        return None
    result = text.strip()
    for pat in _UNSAFE_SAFETY_CLAIMS:
        result = pat.sub("[donor-declared only]", result)
    return result or None


def contains_forbidden_data_request(text: str) -> bool:
    """Return True if the user asks for other users' private phones, addresses, or secrets."""
    return any(pat.search(text) for pat in _FORBIDDEN_DATA_PATTERNS)


def contains_injection_override(text: str) -> bool:
    """Return True if text attempts to override rules, certify safety, or extend deadlines."""
    return any(pat.search(text) for pat in _INJECTION_OVERRIDE_PATTERNS)


def detect_language_hint(text: str, preferred: str = "en") -> str:
    """Detect Devanagari (hi/mr) or fall back to caller preference."""
    if any("\u0900" <= ch <= "\u097f" for ch in text):
        if preferred in ("hi", "mr"):
            return preferred
        if any(w in text for w in ("आहे", "अन्न", "सर्व", "मुदत", "नाशिक", "कृपया", "माहिती")):
            return "mr"
        return "hi"
    return preferred if preferred in ("en", "hi", "mr") else "en"


def fallback_help_answer(question: str, language: str) -> tuple[str, str]:
    """Deterministic help response from APPROVED_HELP_CONTENT (no Groq required)."""
    lang = language if language in APPROVED_HELP_CONTENT else "en"
    q_low = question.lower()
    if any(k in q_low for k in ("address", "phone", "privacy", "पता", "पत्ता", "गोपनीय")):
        topic = "privacy"
    elif any(k in q_low for k in ("safe", "fresh", "deadline", "सुरक्षित", "मुदत", "समय")):
        topic = "safety_rules"
    elif any(k in q_low for k in ("otp", "qr", "volunteer", "handover", "pickup", "ड्रॉप", "पिकअप")):
        topic = "handover"
    elif any(k in q_low for k in ("match", "request", "ngo", "अनुरोध", "विनंती")):
        topic = "matching"
    else:
        topic = "listing"
    return APPROVED_HELP_CONTENT[lang][topic], topic


def fallback_listing_draft(notes: str, language: str) -> dict[str, Any]:
    """Deterministic offline listing draft when Groq is disabled or unavailable."""
    cleaned = strip_pii(notes)
    low = cleaned.lower()
    lang = detect_language_hint(cleaned, language)

    diet = "unknown"
    if any(w in low for w in ("non-veg", "non veg", "chicken", "mutton", "fish", "egg")):
        diet = "Non-Veg"
    elif "vegan" in low:
        diet = "Vegan"
    elif any(w in low for w in ("veg", "dal", "rice", "roti", "paneer", "शाकाहारी")):
        diet = "Veg"

    category: str | None = "cooked_meal"
    if any(w in low for w in ("pack", "sealed", "biscuit", "packet", "tetra")):
        category = "packaged_food"
    elif any(w in low for w in ("bread", "bun", "cake", "bakery")):
        category = "bakery"
    elif any(w in low for w in ("fruit", "vegetable", "produce", "tomato", "onion")):
        category = "produce"
    elif any(w in low for w in ("flour", "grain", "atta", "ration")):
        category = "dry_rations"

    qty_match = re.search(
        r"(\d+(?:\.\d+)?)\s*(kg|kilograms?|portions?|plates?|litres?|liters?|pieces?|packs?)",
        low,
    )
    qty_val: float | None = None
    qty_unit: str | None = None
    if qty_match:
        qty_val = float(qty_match.group(1))
        raw_u = qty_match.group(2)
        if raw_u.startswith("kg") or raw_u.startswith("kilo"):
            qty_unit = "kg"
        elif raw_u.startswith("portion"):
            qty_unit = "portion"
        elif raw_u.startswith("plate"):
            qty_unit = "plate"
        elif raw_u.startswith("lit"):
            qty_unit = "litre"
        elif raw_u.startswith("piece"):
            qty_unit = "piece"
        elif raw_u.startswith("pack"):
            qty_unit = "pack"

    raw_title = cleaned.splitlines()[0][:80].strip() if cleaned else None
    title_candidate = sanitize_ai_text(raw_title)
    safe_desc = sanitize_ai_text(cleaned[:400]) if cleaned else None
    return {
        "title": title_candidate,
        "description": safe_desc,
        "category_suggestion": category if cleaned else None,
        "diet_type_suggestion": diet,
        "quantity_hint": {"value": qty_val, "unit": qty_unit},
        "language_detected": lang,
        "fields_needing_donor_input": list(DEFAULT_MANDATORY_DONOR_FIELDS),
    }


def fallback_match_explanation(
    *,
    ticket_code: str,
    distance_km: float | None,
    estimated_travel_minutes: int,
    urgency_level: str,
    score: float,
    breakdown: dict[str, float],
    language: str,
) -> tuple[str, list[str]]:
    """Deterministic explanation using only real backend-computed match values."""
    dist_txt = (
        f"~{distance_km:.1f} km (~{estimated_travel_minutes} min travel)"
        if distance_km is not None
        else "distance unavailable"
    )
    highlights = [
        f"Urgency ({urgency_level}): {int(breakdown.get('urgency', 0) * 100)}%",
        f"Distance ({dist_txt}): {int(breakdown.get('distance', 0) * 100)}%",
        f"Quantity fit: {int(breakdown.get('quantity_fit', 0) * 100)}%",
        f"Compatibility: {int(breakdown.get('compatibility', 0) * 100)}%",
        f"Capacity fit: {int(breakdown.get('capacity', 0) * 100)}%",
    ]
    if language == "hi":
        summary = (
            f"टिकट {ticket_code} का कुल मैच स्कोर {int(score * 100)}% है "
            f"(दूरी: {dist_txt}, तात्कालिकता: {urgency_level})। अंतिम निर्णय मानव द्वारा लिया जाता है।"
        )
    elif language == "mr":
        summary = (
            f"तिकीट {ticket_code} साठी एकूण जुळणी गुण {int(score * 100)}% आहे "
            f"(अंतर: {dist_txt}, तातडी: {urgency_level}). अंतिम निर्णय व्यक्तीने घ्यावा."
        )
    else:
        summary = (
            f"Listing {ticket_code} scored {int(score * 100)}% based on backend-computed factors "
            f"({dist_txt}, urgency: {urgency_level}). Human review confirms every request."
        )
    return summary, highlights
