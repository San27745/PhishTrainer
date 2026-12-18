import re
from urllib.parse import urlparse

# Privacy / PII redaction patterns
PHONE_REGEX = re.compile(r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}")
CARD_REGEX = re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")
EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,7}\b")
UPI_REGEX = re.compile(r"\b[\w.-]+@(?:okhdfcbank|okaxis|oksbi|okicici|paytm|ybl|upi|apl|axl|ibl)\b", re.IGNORECASE)


def redact_sensitive_info(text: str) -> str:
    """Redact sensitive PII (card numbers, phone numbers, emails, and UPI handles) before storing."""
    if not text:
        return ""
    redacted = CARD_REGEX.sub("[REDACTED_CARD_NUMBER]", text)
    redacted = UPI_REGEX.sub("[REDACTED_UPI_ID]", redacted)
    redacted = EMAIL_REGEX.sub("[REDACTED_EMAIL]", redacted)
    redacted = PHONE_REGEX.sub("[REDACTED_PHONE]", redacted)
    return redacted


# Threat Indicators & Heuristics
SUSPICIOUS_DOMAINS_TLDS = {".xyz", ".top", ".club", ".work", ".click", ".buzz", ".live", ".fit", ".icu", ".cam", ".tk", ".ml", ".ga", ".cf", ".gq"}
SHORTENERS = {"bit.ly", "tinyurl.com", "t.co", "is.gd", "buff.ly", "ow.ly", "cutt.ly", "rb.gy", "rebrand.ly"}
TYPOSQUAT_PATTERNS = ["paypa1", "g00gle", "faceb00k", "amaz0n", "hdfc-secure", "sbi-kyc", "icici-update", "netflix-verify", "apple-support"]

SUSPICIOUS_KEYWORDS = {
    "banking_fraud": ["kyc", "pan card", "debit card", "credit card", "upi pin", "bank account", "freeze", "screen share", "anydesk", "quicksupport", "teamviewer", "fund transfer"],
    "sms_fraud": ["electricity disconnected", "bill unpaid", "lottery", "prize", "cashback", "points expiring", "urgent sms", "telecom disconnection", "sim blocked"],
    "delivery_fraud": ["held parcel", "redelivery fee", "customs duty", "courier tracking", "incomplete address", "package pending", "reschedule delivery"],
    "social_media_fraud": ["instagram copyright", "account violation", "vote for me", "giveaway", "crypto investment", "emergency money", "recovery code"],
    "email_phishing": ["invoice attached", "unauthorized login", "password reset requested", "payroll update", "ceo request", "wire transfer", "verify your credentials", "suspended within 24 hours"],
    "qr_code_fraud": ["scan qr to receive", "scan this code to get refund", "payment qr", "scan to receive payment"],
    "phone_call_fraud": ["cbi officer", "police arrest warrant", "customs parcel drugs", "digital arrest", "narcotics bureau", "call immediately"],
}


def analyze_content(submitted_type: str, content: str):
    """
    Evaluate submitted content (url, message_text, or email_text).
    Returns: (predicted_category, risk_level, confidence, explanation)
    """
    text_lower = (content or "").lower().strip()
    flags = []
    category_scores = {cat: 0 for cat in SUSPICIOUS_KEYWORDS}

    # 1. URL Analysis
    if submitted_type == "url":
        url_to_parse = content if content.startswith(("http://", "https://")) else f"http://{content}"
        parsed = urlparse(url_to_parse)
        netloc = parsed.netloc.lower()

        if any(netloc.endswith(tld) for tld in SUSPICIOUS_DOMAINS_TLDS):
            flags.append(f"Uses a high-risk generic top-level domain ({parsed.netloc.split('.')[-1]}).")

        if any(shortener in netloc for shortener in SHORTENERS):
            flags.append("Uses a shortened URL (hides final destination).")

        if any(typo in netloc for typo in TYPOSQUAT_PATTERNS):
            flags.append("Domain name contains deceptive lookalike characters (typosquatting).")

        if re.search(r"\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}", netloc):
            flags.append("Direct IP address host used instead of an authentic domain name.")

        if "@" in parsed.netloc:
            flags.append("Deceptive '@' symbol in URL used to mask the true destination.")

        # Match category hints in url path/query
        for cat, keywords in SUSPICIOUS_KEYWORDS.items():
            for kw in keywords:
                if kw.replace(" ", "") in text_lower or kw in text_lower:
                    category_scores[cat] += 2

    # 2. Text / Email Analysis
    else:
        # Check urgency
        if any(u in text_lower for u in ["urgent", "immediately", "within 24 hours", "suspended today", "act now", "final warning", "tonight"]):
            flags.append("High urgency pretext designed to create panic and bypass critical thinking.")

        # Check credential / sensitive requests
        if any(s in text_lower for s in ["enter password", "provide otp", "share pin", "cvv", "remote access", "pay immediately", "pay via", "settle immediately"]):
            flags.append("Explicit request for credentials, payments, or sensitive access.")

        # Check for embedded links
        found_urls = re.findall(r"(?:https?://|www\.)\S+|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,4}/\S+", content)
        if found_urls:
            flags.append(f"Contains {len(found_urls)} external link(s).")
            for u in found_urls:
                if any(sh in u.lower() for sh in SHORTENERS):
                    flags.append("Includes obfuscated shortened links.")
                    break

        # Count category keyword matches
        for cat, keywords in SUSPICIOUS_KEYWORDS.items():
            for kw in keywords:
                if kw in text_lower:
                    category_scores[cat] += 1

    # Determine highest matching category
    top_cat = "unknown"
    top_score = 0
    for cat, score in category_scores.items():
        if score > top_score:
            top_score = score
            top_cat = cat

    # Default category fallback
    if top_score == 0:
        if submitted_type == "url":
            top_cat = "email_phishing"
        elif submitted_type == "message_text":
            top_cat = "sms_fraud"
        else:
            top_cat = "other"

    # Risk Level & Confidence Calculation
    flag_count = len(flags)
    if flag_count >= 2 or top_score >= 3:
        risk_level = "high"
        confidence = min(98.5, 75.0 + (flag_count * 7) + (top_score * 4))
    elif flag_count == 1 or top_score >= 1:
        risk_level = "medium"
        confidence = min(85.0, 55.0 + (flag_count * 10) + (top_score * 5))
    else:
        risk_level = "low"
        confidence = 65.0

    # Build concise readable explanation
    if flags:
        explanation_body = "Identified Threat Indicators:\n" + "\n".join(f"- {f}" for f in flags)
    else:
        explanation_body = "No overt high-risk threat indicators detected in this content. Continue following standard verification practices before clicking links or sharing credentials."

    if risk_level == "high":
        advice = "\n\nRecommendation: DO NOT open links, download attachments, or reply. Report this incident immediately."
    elif risk_level == "medium":
        advice = "\n\nRecommendation: Exercise caution. Independently verify the sender through official channels before interacting."
    else:
        advice = "\n\nRecommendation: Appears low risk based on automated heuristic patterns, but always verify unfamiliar requests."

    explanation = explanation_body + advice
    return top_cat, risk_level, round(confidence, 2), explanation
