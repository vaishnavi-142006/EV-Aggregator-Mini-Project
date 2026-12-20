"""Topic routing for the bundled public guides.

Vector proximity alone is weak on short questions, especially with offline hashing.
Require matching terminology in the actual passage before using or citing it.
"""

import re

# A guide topic, an English search pattern, and words required in its evidence.
RULES = {
    "connector": (
        r"connectors?|plugs?|compatib\w*|ccs ?2|type[ -]?2|chademo|3[ -]?pin|bharat",
        r"connector|socket|ccs2",
    ),
    "battery": (r"batter(?:y|ies)|soc|degradation", r"battery health|degradation|state of charge"),
    "charging duration and cost": (
        r"costs?|calculat\w*|duration|how long|billable|charging time|how much energy",
        r"billable|formula|estimated charging",
    ),
    "smart pricing": (
        r"pric(?:e|es|ing)|tariffs?|profit margin|peak hours?",
        r"tariff|smart pricing|peak demand",
    ),
    "solar energy": (r"solar|rooftop|renewable", r"solar charging|rooftop|solar energy"),
    "charging basics": (r"ac|dc|fast charg\w*|charging speeds?|onboard", r"onboard|direct current"),
    "safety": (
        r"safety|earthing|electrical|rcd|rccb|sparking|damaged cables?",
        r"earthing|electrical safety|damaged cables",
    ),
    "verification": (r"verif\w*|onboarding|register a host|become a host", r"host verification|onboarding"),
    "booking": (
        r"book(?:ing)?s?|reserved?|reservations?|slots?|cancel\w*|privacy|address",
        r"cancel|privacy|reserved slot",
    ),
    "payment": (r"pay(?:ments?)?|receipts?|upi|razorpay|invoices?", r"receipts?|razorpay|upi"),
    "reviews": (r"reviews?|ratings?|rate a host", r"ratings|can be reviewed"),
}
ALIASES = {
    "कनेक्टर": "connector",
    "ಕನೆಕ್ಟರ್": "connector",
    "ಬ್ಯಾಟರಿ": "battery",
    "बैटरी": "battery",
    "ಸೌರ": "solar",
    "सौर": "solar",
    "ದರ": "pricing",
    "कीमत": "pricing",
    "ಬುಕಿಂಗ್": "booking",
    "बुकिंग": "booking",
    "ಪಾವತಿ": "payment",
    "भुगतान": "payment",
    "ವೆಚ್ಚ": "cost",
    "ಎಷ್ಟು ಸಮಯ": "duration",
    "लागत": "cost",
    "समय": "duration",
    "ಪರಿಶೀಲನೆ": "verification",
    "सत्यापन": "verification",
    "ಸುರಕ್ಷತೆ": "safety",
    "सुरक्षा": "safety",
}
UNKNOWN = {
    "en": "I couldn't find an answer in the verified EV guides. Try a question about connectors, charging costs, bookings or battery care.",
    "kn": "ಪರಿಶೀಲಿಸಿದ ಇವಿ ಮಾರ್ಗದರ್ಶಿಗಳಲ್ಲಿ ಈ ಪ್ರಶ್ನೆಗೆ ಉತ್ತರ ಸಿಗಲಿಲ್ಲ. ಚಾರ್ಜಿಂಗ್, ವೆಚ್ಚ ಅಥವಾ ಬುಕಿಂಗ್ ಬಗ್ಗೆ ಕೇಳಿ.",
    "hi": "सत्यापित ईवी गाइड में इस सवाल का जवाब नहीं मिला। चार्जिंग, लागत या बुकिंग के बारे में पूछें।",
}


def normalized(text):
    q = text.lower()
    for phrase, term in ALIASES.items():
        if phrase in q:
            q += " " + term
    return re.sub(r"\btype[ -]?2\b", "type 2", re.sub(r"\bccs ?2\b", "ccs2", q))


def guide_topics(q):
    if re.search(
        r"\b(warrant\w*|insurance|politics|horoscope|weather forecast|capital of|stock market|tax credits?|legal advice|repair|recall|subsid\w*)\b",
        q,
    ):
        return []
    topics = [topic for topic, (pattern, _) in RULES.items() if re.search(r"\b(?:" + pattern + r")\b", q)]
    if (
        "charging duration and cost" in topics
        and "battery" in topics
        and not any(t in q for t in ("health", "life", "safety"))
    ):
        topics.remove("battery")
    if "connector" in topics and "charging basics" in topics:
        topics.remove("charging basics")
    if "verification" in topics and "safety" in topics:
        topics.remove("safety")
    return topics


def public_question(q, topics):
    # Retain comparisons, intent, and supported technology names, never raw text,
    # names, addresses, identifiers, numbers from accounts, or live tool results.
    safe = re.sub(r"\S+@\S+|https?://\S+", " ", q)
    terms = re.findall(
        r"\b(?:type 2|ccs2|chademo|bharat|3[ -]?pin|ac|dc|fast|slow|overnight|"
        r"scooter|car|compatible|compatibility|onboard|heat|battery|health|degradation|"
        r"solar|safety|earthing|cable|duration|cost|efficiency|price|peak|tariff|"
        r"how|what|when|why|which|difference|between|compare|vs|charge|charging|"
        r"calculate|connector|connectors|improve|protect|avoid|reduce|support|supports)\b",
        safe,
    )
    intent = " ".join(terms[:24])
    return (
        "Answer this EV question using the supplied guide. Topics: "
        + ", ".join(topics)
        + ". Specific request: "
        + (intent or topics[0])
        + "?"
    )


def select_evidence(q, topics, candidates):
    """Rank relevant sections and keep each guide once, with at most two guides."""
    if not topics:
        return []
    focus = set(re.findall(r"\b(?:type 2|ccs2|chademo|bharat|3.pin|refund|solar|earthing|verification)\b", q))
    words = set(re.findall(r"[a-z0-9]+", q)) - set(
        "i a is as at how can for to the my what in on be of are does why which and an from it ev do a with about tell me".split()
    )
    best = {}
    for c in candidates:
        body = c["content"].lower()
        matches = [t for t in topics if re.search(RULES[t][1], body)]
        if not matches:
            continue
        tokens = set(re.findall(r"[a-z0-9]+", body))
        hits = len(words & tokens)
        exact = sum(term in body for term in focus)
        if focus and not exact:
            continue
        if not hits and not exact and c["similarity"] < 0.12:
            continue
        if len(words) >= 5 and hits < 2 and not exact:
            continue
        score = 3 * exact + hits + c["similarity"] + 0.5 * (topics[0] in matches)
        previous = best.get(c["source"])
        if not previous or previous[0] < score:
            best[c["source"]] = (score, c, matches)
    used, covered = [], set()
    for _, chunk, matches in sorted(best.values(), key=lambda row: row[0], reverse=True):
        if not set(matches) - covered:
            continue
        used.append(chunk)
        covered.update(matches)
        if len(used) == 2:
            break
    return used
