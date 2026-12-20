import json
import re
from app.rag.grounding import UNKNOWN, normalized, guide_topics, public_question, select_evidence
from typing import Any, Dict, List

import httpx
from sqlalchemy.orm import Session

from app.ai.tool_registry import get_authorized_live_context
from app.core.config import settings
from app.models.ai_energy import ChatMessage, Conversation
from app.models.auth import User
from app.rag.vector_store import get_vector_store

# Only allowlisted EV terms and public knowledge excerpts can leave this service.
TOPICS = {
    "booking": ("book", "slot", "reservation", "ಬುಕಿಂಗ್", "ಕಾಯ್ದಿರ", "बुकिंग", "स्लॉट"),
    "payment": ("pay", "receipt", "ಪಾವತಿ", "ಹಣ", "भुगतान", "रसीद"),
    "nearby charger": (
        "near",
        "find",
        "station",
        "recommend",
        "availability",
        "available",
        "ಹತ್ತಿರ",
        "ಚಾರ್ಜರ್",
        "ಲಭ್ಯ",
        "नज़दीक",
        "नजदीक",
        "पास",
        "चार्जर",
        "उपलब्ध",
    ),
    "connector": ("connector", "compatib", "ಕನೆಕ್ಟರ್", "कनेक्टर"),
    "battery": ("battery", "ಬ್ಯಾಟರಿ", "बैटरी"),
    "charging duration and cost": ("time", "cost", "duration", "ಎಷ್ಟು ಸಮಯ", "ವೆಚ್ಚ", "लागत", "समय", "खर्च"),
    "verification": ("verif", "ಪರಿಶೀಲನೆ", "ಸತ್ಯापन", "सत्यापन"),
    "earnings": ("profit", "earn", "income", "ಆದಾಯ", "ಗಳಿಕೆ", "आय", "कमाई"),
    "solar energy": ("solar", "ಸೌರ", "सौर"),
    "smart pricing": ("pric", "tariff", "ದರ", "ಬೆಲೆ", "कीमत", "दर"),
    "navigation": ("navigat", "route", "map", "ದಾರಿ", "ನಕ್ಷೆ", "रास्ता", "नक्शा"),
    "platform statistics": ("statistics", "totals", "ಅಂಕಿ", "आँकड़े"),
}


def summarize(q, lang, ctx, chunks):
    def t(en, kn, hi):
        return {"kn": kn, "hi": hi}.get(lang, en)

    parts = []
    if "recommended_stations" in ctx:
        parts.append(
            t(
                "Recommendations near the selected area. Check slots before booking.",
                "ಆಯ್ಕೆ ಮಾಡಿದ ಪ್ರದೇಶದ ಸಮೀಪದ ಕೇಂದ್ರಗಳು. ಸಮಯದ ಲಭ್ಯತೆಯನ್ನು ಪರಿಶೀಲಿಸಿ.",
                "चुने क्षेत्र के पास के स्टेशन। बुकिंग से पहले स्लॉट जाँचें।",
            )
        )
        for s in ctx["recommended_stations"]:
            parts.append(
                f"• {s['name']}, {s['city']} · {s['distance_km']} km · ₹{s['price_per_kwh']}/kWh · {s['power_kw']} kW"
            )
        if not ctx["recommended_stations"]:
            parts.append(
                t(
                    "No ranked matches. Check the vehicle and map filters.",
                    "ಹೊಂದಾಣಿಕೆ ಇಲ್ಲ. ವಾಹನ ಮತ್ತು ನಕ್ಷೆಯ ಆಯ್ಕೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.",
                    "मेल नहीं मिला। वाहन और नक्शे के फ़िल्टर जाँचें।",
                )
            )
    for key, label in [
        ("recent_bookings", t("Recent bookings", "ಇತ್ತೀಚಿನ ಬುಕಿಂಗ್", "हाल की बुकिंग")),
        ("recent_payments", t("Payments", "ಪಾವತಿಗಳು", "भुगतान")),
    ]:
        if key in ctx:
            parts.append(label + " · " + str(len(ctx[key])))
            for row in ctx[key]:
                parts.append(
                    f"• {row.get('reference') or row['transaction_id']} · {row['status']} · "
                    + (t("estimate ", "ಅಂದಾಜು ", "अनुमान ") if "reference" in row else "")
                    + f"₹{row.get('estimated_cost_inr', row.get('amount_inr'))}"
                )
    if "verification_status" in ctx and "verif" in q:
        parts.append(t("Host verification", "ಹೋಸ್ಟ್ ಪರಿಶೀಲನೆ", "होस्ट सत्यापन") + " · " + ctx["verification_status"])
    if "earnings_summary" in ctx:
        es = ctx["earnings_summary"]
        parts.append(
            t("Net profit", "ನಿವ್ವಳ ಲಾಭ", "शुद्ध लाभ")
            + f" · ₹{es['total_net_profit_inr']} · {es['total_energy_kwh']} kWh"
        )
    if "pending_bookings_count" in ctx:
        parts.append(
            t("Pending bookings", "ಬಾಕಿ ಬುಕಿಂಗ್", "लंबित बुकिंग") + " · " + str(ctx["pending_bookings_count"])
        )
    if "platform_counts" in ctx:
        c = ctx["platform_counts"]
        parts.append(
            t(
                "Stations / bookings / active sessions",
                "ಕೇಂದ್ರ / ಬುಕಿಂಗ್ / ಸಕ್ರಿಯ ಸೆಷನ್",
                "स्टेशन / बुकिंग / सक्रिय सत्र",
            )
            + f" · {c['total_stations']} / {c['total_bookings']} / {c['active_sessions']}"
        )
    if "stations" in ctx and any(k in q for k in ("station", "charger", "pric", "solar")):
        for s in ctx["stations"][:6]:
            parts.append(f"{s['name']} · {s['availability']} · ₹{s['price_per_kwh']}/kWh")
    if any(k in q for k in ("connector", "vehicle", "battery")) and "vehicles" in ctx:
        for v in ctx["vehicles"]:
            parts.append(
                f"{v['name']} · {v['capacity_kwh']} kWh · {v['battery_pct']}% → {v['target_pct']}% · {v['connectors']}"
            )
        if not ctx["vehicles"]:
            parts.append(
                t(
                    "Add a vehicle to check connectors.",
                    "ಕನೆಕ್ಟರ್ ಪರಿಶೀಲಿಸಲು ವಾಹನ ಸೇರಿಸಿ.",
                    "कनेक्टर जाँचने के लिए वाहन जोड़ें।",
                )
            )
    if "duration" in q:
        parts.append(
            t(
                "Open Cost Calculator. Cost is billed kWh × the booked rate. Time depends on energy and effective charging power.",
                "ವೆಚ್ಚದ ಕ್ಯಾಲ್ಕುಲೇಟರ್ ತೆರೆಯಿರಿ. ವೆಚ್ಚ = ಬಳಕೆಯ kWh × ಬುಕಿಂಗ್ ದರ. ಸಮಯವು ಶಕ್ತಿ ಮತ್ತು ಚಾರ್ಜಿಂಗ್ ಸಾಮರ್ಥ್ಯವನ್ನು ಅವಲಂಬಿಸುತ್ತದೆ.",
                "लागत कैलकुलेटर खोलें। लागत = बिल किए गए kWh × बुकिंग दर। समय ऊर्जा और चार्जिंग पावर पर निर्भर है।",
            )
        )
    if "navigation" in q:
        parts.append(
            t(
                "In Charging Map choose From and To, then Find route. Drag a pin for a precise pickup.",
                "Charging Map ನಲ್ಲಿ From ಮತ್ತು To ಆಯ್ಕೆ ಮಾಡಿ, Find route ಒತ್ತಿ. ಪಿನ್ ಅನ್ನು ಸರಿಸಬಹುದು.",
                "Charging Map में From और To चुनें और Find route दबाएँ। स्थान बदलने के लिए पिन खींचें।",
            )
        )
    if "smart pricing" in q:
        parts.append(
            t(
                "Review Smart Pricing. Demand, solar generation and peak times affect suggestions. Existing rates stay locked.",
                "Smart Pricing ನಲ್ಲಿ ಬೇಡಿಕೆ, ಸೌರ ಶಕ್ತಿ ಮತ್ತು ಸಮಯ ಆಧರಿಸಿದ ದರ ನೋಡಿ. ಹಳೆಯ ಬುಕಿಂಗ್ ದರ ಬದಲಾಗುವುದಿಲ್ಲ.",
                "Smart Pricing में मांग, सौर ऊर्जा और समय पर आधारित सुझाव देखें। पुरानी बुकिंग की दर नहीं बदलेगी।",
            )
        )
    if "solar" in q:
        parts.append(
            t(
                "Schedule charging during solar production to reduce grid use.",
                "ಗ್ರಿಡ್ ಬಳಕೆ ಕಡಿಮೆ ಮಾಡಲು ಸೌರ ಉತ್ಪಾದನೆಯ ಸಮಯದಲ್ಲಿ ಚಾರ್ಜ್ ಮಾಡಿ.",
                "ग्रिड का उपयोग घटाने के लिए सौर उत्पादन के समय चार्ज करें।",
            )
        )
    return "\n".join(parts)


def get_suggested_questions(role: str) -> List[str]:
    if role == "admin":
        return ["Show platform statistics", "What are the host verification rules?"]
    if role == "charging_host":
        return [
            "What is my current host verification status?",
            "How much net earnings have I made so far?",
            "How does smart dynamic pricing recommend tariffs?",
            "How can solar energy improve my station's score?",
            "How do I manage pending booking requests?",
        ]
    return [
        "Recommend the best nearby charger for my EV",
        "Check my recent bookings and payment status",
        "How are charging cost and time calculated?",
        "Which connector does my vehicle support?",
        "Tips for battery health and low-battery charging",
    ]


async def _call_external_llm(topics, language, rag_chunks, question):
    provider = settings.LLM_PROVIDER.lower()
    if not settings.LLM_API_KEY or provider in {"", "none"} or not rag_chunks or not topics:
        return None
    if not set(topics).issubset(
        {
            "battery",
            "solar energy",
            "charging duration and cost",
            "smart pricing",
            "connector",
            "charging basics",
            "safety",
        }
    ):
        return None
    base_url = settings.LLM_BASE_URL.rstrip("/") or {
        "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
        "openai": "https://api.openai.com/v1",
    }.get(provider, "")
    if not base_url.startswith("https://"):
        return None
    message = public_question(question, topics)
    lang_label = {
        "en": "English",
        "kn": "Kannada (with technical EV terms)",
        "hi": "Hindi (with technical EV terms)",
    }.get(language, "English")
    system_prompt = (
        "You are EV Assistant for EV Aggregator. Answer accurately using ONLY the provided "
        "public EV knowledge excerpts. If the evidence is insufficient, reply only NO_EVIDENCE. Do not reference user accounts or quote numeric tariffs. Never fabricate station availability, prices, "
        f"or financial numbers. Respond in {lang_label}."
    )
    context_blob = json.dumps(
        {"knowledge_excerpts": [c["content"] for c in rag_chunks[:2]]}, ensure_ascii=False
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
                json={
                    "model": settings.LLM_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"Context:\n{context_blob}\n\nQuestion: {message}"},
                    ],
                    "temperature": 0.2,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"]
    except Exception:
        return None
    return None


async def handle_assistant_message(
    db: Session,
    user: User,
    message: str,
    language: str = "en",
    conversation_id: int | None = None,
    lat=None,
    lon=None,
) -> Dict[str, Any]:
    role = user.role.name if user.role else "ev_user"
    conv = None
    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user.id,
                Conversation.is_cleared.is_(False),
            )
            .first()
        )
    if not conv:
        conv = Conversation(
            user_id=user.id,
            role_context=role,
            language=language,
            title=message[:60],
        )
        db.add(conv)
        db.flush()

    db.add(ChatMessage(conversation_id=conv.id, sender="user", content=message, mode_used="user_input"))

    q = normalized(message)
    topics = guide_topics(q)
    # Scope live tools to explicit questions about an account, a route, or a nearby station.
    actions = [name for name, terms in TOPICS.items() if any(w in q for w in terms)]
    live_query = q + " " + " ".join(actions)
    personal = re.search(
        r"\b(my|recent|pending|history|status|earnings|statistics|totals|nearby|nearest|recommend|directions|navigate|route|navigation|cheapest|find)\b",
        q,
    )
    local_language = any(
        w in q for w in ("ನನ್ನ", "ಹತ್ತಿರ", "ಬುಕಿಂಗ್", "ಪಾವತಿ", "ನಕ್ಷೆ", "मेरे", "मेरी", "बुकिंग", "भुगतान", "पास", "नक्शा")
    )
    wants_live = bool(personal or local_language or "near me" in q or "low battery" in q)
    if re.search(r"\b(warrant\w*|insurance|repair|recall|capital of|subsid\w*)\b", q):
        wants_live = False
    live_parts = ""
    if re.search(r"\b(how do i|can i|how to|how can i|when can i)\b", q) and any(
        t in topics for t in ("booking", "payment", "verification")
    ):
        wants_live = False
    if wants_live:
        ctx = get_authorized_live_context(db, user, live_query, lat, lon)
        if not any(w in live_query for w in ("nearby charger", "low battery", "cheapest")):
            ctx.pop("recommended_stations", None)
        if not any(w in q for w in ("my vehicle", "my car", "my ev", "my connector", "my battery")):
            ctx.pop("vehicles", None)
        if not any(w in q for w in ("statistics", "totals", "counts", "ಅಂಕಿ", "आँकड़े")):
            ctx.pop("platform_counts", None)
        live_parts = summarize(live_query, language, ctx, [])
    rag_chunks = []
    asking_policy = bool(re.search(r"\b(how|can i|when|policy|cancel\w*|rules|what|privacy|why)\b", q))
    if topics and (asking_policy or not live_parts or not set(topics) <= {"booking", "payment"}):
        try:
            matches = get_vector_store().search(q + " " + " ".join(topics), top_k=24)
            rag_chunks = select_evidence(q, topics, matches)
        except Exception:
            # A missing vector index must not make the rest of the application unavailable.
            rag_chunks = []
    mode_used = "local_rag_fallback"
    guide_reply = ""
    if rag_chunks:
        llm_reply = await _call_external_llm(topics, language, rag_chunks, q)
        if isinstance(llm_reply, str) and "NO_EVIDENCE" in llm_reply.upper():
            rag_chunks = []
        elif (
            isinstance(llm_reply, str)
            and llm_reply.strip()
            and not any(mark in llm_reply.lower() for mark in ("₹", "inr", "available now"))
        ):
            guide_reply = llm_reply.strip()
            mode_used = "llm_rag"
        else:
            # The local answer displays exactly the section cited below.
            rag_chunks = rag_chunks[:1]
            guide_reply = rag_chunks[0]["content"].replace("**", "").replace("#", "").strip()
            prefix = {"hi": "सत्यापित गाइड का अंग्रेज़ी अंश", "kn": "ಪರಿಶೀಲಿಸಿದ ಮಾರ್ಗದರ್ಶಿಯ ಇಂಗ್ಲಿಷ್ ಭಾಗ"}.get(language)
            if prefix:
                guide_reply = prefix + "\n" + guide_reply
    reply = "\n\n".join(p for p in [live_parts, guide_reply] if p)
    if not reply:
        mode_used = "no_evidence"
        reply = UNKNOWN.get(language, UNKNOWN["en"])
    sources = [
        {"source": c["source"], "title": c["title"], "similarity": c["similarity"], "excerpt": c["content"]}
        for c in rag_chunks
    ]
    assistant_msg = ChatMessage(
        conversation_id=conv.id,
        sender="assistant",
        content=reply,
        sources_json=json.dumps(sources),
        mode_used=mode_used,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conv.id,
        "message_id": assistant_msg.id,
        "reply": reply,
        "mode_used": mode_used,
        "language": language,
        "sources": sources,
        "suggested_questions": get_suggested_questions(role),
        "created_at": assistant_msg.created_at.isoformat(),
    }
