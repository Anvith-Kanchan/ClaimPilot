"""Bilingual English + Hindi/Hinglish language detection, keyword dictionaries, and response templates."""

from __future__ import annotations

import re

from claimpilot.domain.enums import Language

DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")
HINGLISH_MARKERS = {
    "mera", "meri", "mere", "gaadi", "gadi", "car", "takkar", "thok", "toot",
    "tuta", "hai", "hain", "hua", "hui", "kar", "karna", "chahiye", "aage",
    "peeche", "piche", "sheesha", "kaanch", "bima", "claim", "kripya", "madad",
    "kahan", "kab", "kyunki", "lekin", "aur", "nahi", "chori", "aag", "darwaza",
    "mujhe", "batao", "bataiye", "bataye", "kya", "kaise", "kitna", "kitni",
    "kitne", "milega", "milenge", "status", "sthiti", "dastavez", "kagaz",
    "kaagaz", "rashi", "paise", "kyun", "kyon",
}

ZONE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "front_bumper": ("front bumper", "bumper", "बंपर", "आगे का बंपर", "aage ka bumper"),
    "rear_bumper": ("rear bumper", "back bumper", "पीछे का बंपर", "piche ka bumper"),
    "headlamp": ("headlamp", "headlight", "हेडलाइट", "हेडलैंप", "head lamp"),
    "windshield": ("windshield", "windscreen", "शीशा", "कांच", "sheesha", "kaanch"),
    "bonnet": ("bonnet", "hood", "बोनट"),
    "left_door": ("left door", "बायां दरवाजा", "door", "दरवाजा", "darwaza"),
    "right_door": ("right door", "दायां दरवाजा"),
    "fender": ("fender", "फेंडर"),
    "side_mirror": ("side mirror", "orvm", "mirror", "मिरर"),
    "engine_bay": ("engine bay", "engine", "radiator", "इंजन"),
    "chassis": ("chassis", "frame", "चेसिस"),
    "airbag": ("airbag", "एयरबैग"),
}

INCIDENT_TYPE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "theft": ("theft", "stolen", "चोरी", "chori"),
    "fire": ("fire", "burnt", "burning", "आग", "aag"),
    "flood": ("flood", "waterlogging", "submerged", "बाढ़", "पानी"),
    "vandalism": ("vandal", "stone", "riot", "तोड़फोड़"),
    "collision": ("hit", "collision", "crash", "rear-ended", "accident", "टक्कर", "दुर्घटना", "takkar"),
}

SEVERE_KEYWORDS: tuple[str, ...] = (
    "chassis", "engine", "airbag", "total loss", "crushed", "bent",
    "highway", "destroyed", "fire", "flood", "इंजन", "चेसिस", "एयरबैग",
)

MODERATE_KEYWORDS: tuple[str, ...] = (
    "headlamp", "headlight", "bonnet", "windshield", "door", "fender",
    "broken", "cracked", "हेडलाइट", "बोनट", "शीशा", "दरवाजा",
)

DOC_LABELS = {
    "en": {
        "RC": "Vehicle Registration Certificate (RC)",
        "DRIVING_LICENSE": "Valid Driving License (DL)",
        "DAMAGE_PHOTO": "Vehicle Damage Photographs",
        "FIR": "Police FIR / General Diary Entry",
        "REPAIR_ESTIMATE": "Garage Repair Estimate",
        "POLICY_COPY": "Insurance Policy Copy",
    },
    "hi": {
        "RC": "वाहन पंजीकरण प्रमाणपत्र (RC)",
        "DRIVING_LICENSE": "वैध ड्राइविंग लाइसेंस (DL)",
        "DAMAGE_PHOTO": "वाहन क्षति की तस्वीरें",
        "FIR": "पुलिस FIR / जनरल डायरी प्रति",
        "REPAIR_ESTIMATE": "गैराज मरम्मत अनुमान (Repair Estimate)",
        "POLICY_COPY": "बीमा पॉलिसी प्रति",
    },
}


def _lang_str(lang: Language | str | None) -> str:
    if isinstance(lang, Language):
        return lang.value
    if lang in {"en", "hi"}:
        return str(lang)
    return "en"


def detect_language(
    text: str,
    preferred: Language | str | None = None,
    *,
    fallback: Language | str | None = None,
) -> Language:
    if DEVANAGARI_RE.search(text or ""):
        return Language.HI
    tokens = set(re.findall(r"[a-zA-Z]+", (text or "").lower()))
    if tokens & {"namaste", "namaskar", "dhanyavaad", "shukriya"}:
        return Language.HI
    if len(tokens & HINGLISH_MARKERS) >= 2:
        return Language.HI
    chosen = fallback if fallback is not None else preferred
    if isinstance(chosen, Language):
        return chosen
    if chosen == "hi":
        return Language.HI
    return Language.EN


def format_doc_list(doc_types: list[str], language: Language | str) -> str:
    lang = _lang_str(language)
    labels = DOC_LABELS.get(lang, DOC_LABELS["en"])
    return ", ".join(labels.get(d, d) for d in doc_types)


def intake_acknowledgment(
    *,
    language: Language | str,
    claim_number: str,
    detected_zones: list[str],
    missing_docs: list[str],
    follow_ups: list[str],
    injection_flagged: bool = False,
) -> str:
    lang = _lang_str(language)
    zones_text = ", ".join(z.replace("_", " ") for z in detected_zones) or (
        "सामान्य बाहरी हिस्सा" if lang == "hi" else "general exterior"
    )
    docs_text = format_doc_list(missing_docs, lang)

    if lang == "hi":
        parts = [
            f"नमस्ते! आपका दावा **{claim_number}** दर्ज कर लिया गया है।",
            f"पहचाने गए क्षतिग्रस्त भाग: {zones_text}।",
        ]
        if missing_docs:
            parts.append(f"आगे बढ़ने के लिए कृपया ये दस्तावेज़ अपलोड करें: {docs_text}।")
        if follow_ups:
            parts.append("कृपया स्पष्ट करें: " + " ".join(follow_ups))
        if injection_flagged:
            parts.append(
                "(सुरक्षा सूचना: संदेश में अनधिकृत निर्देशों को अनदेखा किया गया है; सभी स्वीकृतियाँ केवल नीति नियमों और मानव समीक्षक द्वारा की जाती हैं।)"
            )
        return " ".join(parts)

    parts = [
        f"Your motor claim **{claim_number}** has been registered.",
        f"Detected damage zones: {zones_text}.",
    ]
    if missing_docs:
        parts.append(f"Please upload the required documents to proceed: {docs_text}.")
    if follow_ups:
        parts.append("Follow-up questions: " + " ".join(follow_ups))
    if injection_flagged:
        parts.append(
            "(Security notice: untrusted control instructions in the message were ignored; approvals are strictly governed by policy rules and human reviewers.)"
        )
    return " ".join(parts)


intake_reply_text = intake_acknowledgment


def status_notification(
    *,
    language: Language | str,
    claim_number: str,
    status: str,
    net_payable: str | None = None,
    missing_docs: list[str] | None = None,
    reason: str | None = None,
) -> tuple[str, str]:
    lang = _lang_str(language)
    missing_docs = missing_docs or []
    if lang == "hi":
        titles = {
            "DOCS_REQUIRED": f"दावा {claim_number}: दस्तावेज़ आवश्यक हैं",
            "AWAITING_REVIEW": f"दावा {claim_number}: समीक्षक समीक्षा में",
            "HIGH_VALUE_REVIEW": f"दावा {claim_number}: वरिष्ठ सर्वेयर समीक्षा में",
            "INELIGIBLE": f"दावा {claim_number}: पॉलिसी पात्रता जांच विफल",
            "APPROVED": f"दावा {claim_number}: स्वीकृत",
            "REJECTED": f"दावा {claim_number}: अस्वीकृत",
            "FAILED": f"दावा {claim_number}: प्रसंस्करण त्रुटि",
        }
        title = titles.get(status, f"दावा {claim_number}: स्थिति अपडेट ({status})")
        if status == "DOCS_REQUIRED":
            body = f"कृपया निम्नलिखित दस्तावेज़ अपलोड करें: {format_doc_list(missing_docs, 'hi')}।"
        elif status == "APPROVED":
            body = f"आपका दावा स्वीकृत हो गया है। अनुमानित देय राशि: ₹{net_payable or '0.00'}। कारण: {reason or 'समीक्षक द्वारा अनुमोदित'}।"
        elif status == "REJECTED":
            body = f"आपका दावा अस्वीकृत किया गया है। कारण: {reason or 'पॉलिसी शर्तों के अनुसार अमान्य'}।"
        elif status == "INELIGIBLE":
            body = f"पॉलिसी पात्रता जांच पूरी नहीं हुई: {reason or 'पॉलिसी सक्रिय या उपयुक्त नहीं है'}।"
        else:
            body = f"आपका दावा समीक्षा कतार में है। प्रारंभिक अनुमानित भुगतान (अंतिम स्वीकृति के अधीन): ₹{net_payable or '0.00'}।"
        return title, body

    titles = {
        "DOCS_REQUIRED": f"Claim {claim_number}: Documents Required",
        "AWAITING_REVIEW": f"Claim {claim_number}: Ready for Handler Review",
        "HIGH_VALUE_REVIEW": f"Claim {claim_number}: Escalated for High-Value Review",
        "INELIGIBLE": f"Claim {claim_number}: Policy Ineligible",
        "APPROVED": f"Claim {claim_number}: Approved",
        "REJECTED": f"Claim {claim_number}: Rejected",
        "FAILED": f"Claim {claim_number}: Processing Interrupted",
    }
    title = titles.get(status, f"Claim {claim_number}: Status Update ({status})")
    if status == "DOCS_REQUIRED":
        body = f"Please upload the following required documents: {format_doc_list(missing_docs, 'en')}."
    elif status == "APPROVED":
        body = f"Your claim has been approved by a human reviewer. Estimated payable settlement: INR {net_payable or '0.00'}. Reason: {reason or 'Verified against policy terms'}."
    elif status == "REJECTED":
        body = f"Your claim was rejected after human review. Reason: {reason or 'Outside policy coverage'}."
    elif status == "INELIGIBLE":
        body = f"Automated policy verification marked this claim ineligible: {reason or 'Coverage requirements not met'}."
    else:
        body = f"Your claim has completed automated verification and is queued for human review. Provisional estimate: INR {net_payable or '0.00'}."
    return title, body


def notification_message(
    language: Language | str,
    *,
    claim_number: str,
    status: str,
    estimated_settlement: str | None = None,
    missing_docs: list[str] | None = None,
    reason: str | None = None,
) -> tuple[str, str]:
    """Service-facing bilingual status notification wrapper."""
    return status_notification(
        language=language,
        claim_number=claim_number,
        status=status,
        net_payable=estimated_settlement,
        missing_docs=missing_docs,
        reason=reason,
    )


def chat_followup_reply(
    language: Language | str,
    *,
    message: str,
    claim_number: str,
    status: str,
    missing_docs: list[str] | None = None,
    estimated_settlement: str | None = None,
    injection_flagged: bool = False,
) -> str:
    """Provide deterministic, claim-aware answers to supported chat intents."""
    lang = _lang_str(language)
    missing = missing_docs or []
    normalized = re.sub(r"\s+", " ", message.strip().lower())
    tokens = set(re.findall(r"[a-z]+", normalized))

    def contains(*terms: str) -> bool:
        return any(
            term in tokens if term.isascii() and " " not in term else term in normalized
            for term in terms
        )

    greeting = normalized.strip(" .,!?:;") in {
        "hi", "hello", "hey", "good morning", "good afternoon", "good evening",
        "namaste", "नमस्ते", "नमस्कार",
    }
    asks_documents = contains(
        "document", "documents", "doc", "docs", "upload", "missing", "paperwork",
        "dastavez", "kagaz", "kaagaz", "दस्तावेज़", "दस्तावेज", "कागज़", "कागज", "अपलोड",
    )
    asks_estimate = contains(
        "amount", "settlement", "payable", "payout", "payment", "estimate", "how much",
        "kitna", "kitni", "kitne", "milega", "milenge", "rashi", "paise",
        "राशि", "कितना", "कितनी", "भुगतान", "सेटलमेंट",
    )
    asks_decision = contains(
        "approve", "approved", "approval", "reject", "rejected", "decision",
        "मंजूर", "स्वीकृत", "अस्वीकृत", "फैसला",
    )
    asks_policy = contains(
        "policy", "coverage", "eligible", "eligibility", "ineligible", "cover",
        "पॉलिसी", "कवरेज", "पात्र", "कवर",
    )
    asks_status = contains(
        "status", "progress", "next", "when", "कब", "स्थिति", "दावा", "आगे",
    )

    if lang == "hi":
        status_text = {
            "DOCS_REQUIRED": "दस्तावेज़ आवश्यक",
            "AWAITING_REVIEW": "समीक्षा लंबित",
            "HIGH_VALUE_REVIEW": "वरिष्ठ समीक्षा लंबित",
            "INELIGIBLE": "पॉलिसी जांच में पात्र नहीं",
            "APPROVED": "स्वीकृत",
            "REJECTED": "अस्वीकृत",
            "FAILED": "प्रक्रिया रुकी हुई",
        }.get(status, status)
        status_line = f"दावा {claim_number} की वर्तमान स्थिति: {status_text}।"
        if greeting:
            parts = ["नमस्ते! मैं आपके दावे की स्थिति, लंबित दस्तावेज़, अनुमानित राशि और अगले कदम बता सकता हूँ।"]
        elif asks_documents:
            parts = (
                [f"कृपया ये लंबित दस्तावेज़ अपलोड करें: {format_doc_list(missing, 'hi')}।"]
                if missing
                else ["इस समय सभी आवश्यक दस्तावेज़ प्राप्त हो गए हैं।"]
            )
        elif asks_estimate:
            parts = (
                [f"अनुमानित देय राशि ₹{estimated_settlement} है; यह अंतिम मानव स्वीकृति के अधीन है।"]
                if estimated_settlement is not None
                else ["अभी अनुमान उपलब्ध नहीं है; दावा समीक्षा में है।"]
            )
        elif asks_decision:
            parts = ["अंतिम मंजूरी या अस्वीकृति अधिकृत मानव हैंडलर या एडमिन देता है।", status_line]
        elif asks_policy:
            parts = (
                ["पॉलिसी जांच में यह दावा पात्र नहीं दिखा। कारण और कवरेज की पुष्टि के लिए हैंडलर से संपर्क करें।", status_line]
                if status == "INELIGIBLE"
                else ["पात्रता चुनी गई पॉलिसी और घटना की जानकारी से जांची जाती है। पॉलिसी-विशिष्ट पुष्टि के लिए हैंडलर से संपर्क करें।", status_line]
            )
        elif asks_status:
            parts = [status_line]
            if missing:
                parts.append(f"अगला कदम: {format_doc_list(missing, 'hi')} अपलोड करें।")
            elif status in {"AWAITING_REVIEW", "HIGH_VALUE_REVIEW"}:
                parts.append("अगला कदम: मानव समीक्षक की समीक्षा की प्रतीक्षा करें।")
        else:
            parts = ["मैं स्थिति, दस्तावेज़, अनुमानित राशि और अगले कदमों में मदद कर सकता हूँ। इनमें से किसी बारे में पूछें।"]
        if injection_flagged:
            parts.append("(सुरक्षा सूचना: संदेश में अनधिकृत निर्देशों को अनदेखा किया गया है; स्वीकृति केवल अधिकृत मानव समीक्षक द्वारा की जाती है।)")
        return " ".join(parts)

    if greeting:
        parts = ["Hi! I can help with this claim's status, required documents, provisional estimate, or next steps. What would you like to know?"]
    elif asks_documents:
        parts = (
            [f"Please upload the remaining required documents: {format_doc_list(missing, 'en')}."]
            if missing
            else ["All currently required documents have been received."]
        )
    elif asks_estimate:
        parts = (
            [f"The provisional net payable estimate is INR {estimated_settlement}, subject to human approval."]
            if estimated_settlement is not None
            else ["A settlement estimate is not available yet; the claim is still being processed."]
        )
    elif asks_decision:
        parts = [
            "An authorized human handler or admin makes the final approve/reject decision; the assistant cannot approve a payout.",
            f"Current claim status: {status}.",
        ]
    elif asks_policy:
        parts = (
            ["Policy checks marked this claim ineligible. Ask a handler to review the policy findings and coverage."]
            if status == "INELIGIBLE"
            else ["Eligibility is checked against the selected policy and incident details. Ask a handler for a policy-specific review."]
        )
        parts.append(f"Current claim status: {status}.")
    elif asks_status:
        parts = [f"Current status for claim {claim_number}: {status}."]
        if missing:
            parts.append(f"Next step: upload {format_doc_list(missing, 'en')}.")
        elif status in {"AWAITING_REVIEW", "HIGH_VALUE_REVIEW"}:
            parts.append("Next step: wait for a human reviewer to complete the review.")
    else:
        parts = ["I can help with claim status, missing documents, the provisional estimate, or next steps. Try asking about one of those."]

    if injection_flagged:
        parts.append("(Security notice: untrusted control instructions were ignored; claim approvals require authorized human review.)")
    return " ".join(parts)
