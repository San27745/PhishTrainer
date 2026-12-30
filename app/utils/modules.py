import re
from urllib.parse import urlparse, parse_qs
from markupsafe import Markup, escape

FRAUD_CATEGORIES = [
    ("email_phishing", "Email Phishing"),
    ("banking_fraud", "Banking & UPI Fraud"),
    ("sms_fraud", "SMS / Smishing Fraud"),
    ("phone_call_fraud", "Phone Call / Vishing Fraud"),
    ("delivery_fraud", "Delivery & Courier Scams"),
    ("social_media_fraud", "Social Media & Account Takeover"),
    ("qr_code_fraud", "QR Code / Quishing Fraud"),
    ("other", "Other Cyber Threats"),
]

FRAUD_CATEGORY_MAP = dict(FRAUD_CATEGORIES)

FRAUD_CATEGORY_BADGES = {
    "email_phishing": "primary",
    "banking_fraud": "danger",
    "sms_fraud": "warning",
    "phone_call_fraud": "info",
    "delivery_fraud": "secondary",
    "social_media_fraud": "dark",
    "qr_code_fraud": "success",
    "other": "secondary",
}

VISIBILITY_OPTIONS = [
    ("public", "Public (Visible to all visitors)"),
    ("registered", "Registered Users Only"),
]
VISIBILITY_MAP = dict(VISIBILITY_OPTIONS)

STATUS_OPTIONS = [
    ("draft", "Draft"),
    ("published", "Published"),
    ("archived", "Archived"),
]
STATUS_MAP = dict(STATUS_OPTIONS)

_YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def slugify(text: str) -> str:
    """Convert arbitrary text into a URL-safe lowercase slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", (text or "").strip().lower()).strip("-")
    return cleaned[:160] or "module"


def generate_unique_slug(cursor, base_text: str, exclude_module_id: int = None) -> str:
    """Generate a unique slug against learning_modules."""
    base_slug = slugify(base_text)
    candidate = base_slug
    counter = 2

    while True:
        if exclude_module_id is not None:
            cursor.execute(
                "SELECT module_id FROM learning_modules WHERE slug = %s AND module_id != %s",
                (candidate, exclude_module_id),
            )
        else:
            cursor.execute(
                "SELECT module_id FROM learning_modules WHERE slug = %s",
                (candidate,),
            )
        if not cursor.fetchone():
            return candidate

        suffix = f"-{counter}"
        candidate = f"{base_slug[:180 - len(suffix)]}{suffix}"
        counter += 1


def extract_youtube_video_id(url: str):
    """
    Extract and validate an 11-character YouTube video ID from standard YouTube URLs.
    Returns None if empty or invalid.
    """
    raw = (url or "").strip()
    if not raw:
        return None

    parsed = urlparse(raw)
    if parsed.scheme not in ("http", "https"):
        return None

    host = (parsed.netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]

    video_id = None
    if host == "youtu.be":
        video_id = parsed.path.lstrip("/").split("/")[0]
    elif host in ("youtube.com", "m.youtube.com", "youtube-nocookie.com"):
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif parsed.path.startswith("/embed/") or parsed.path.startswith("/shorts/"):
            parts = [p for p in parsed.path.split("/") if p]
            if len(parts) >= 2:
                video_id = parts[1]

    if video_id and _YOUTUBE_ID_RE.match(video_id):
        return video_id
    return None


def extract_youtube_embed_url(url: str):
    """
    Validate a YouTube URL and return a privacy-enhanced embed URL,
    or None if empty/invalid.
    """
    video_id = extract_youtube_video_id(url)
    if video_id:
        return f"https://www.youtube-nocookie.com/embed/{video_id}"
    return None


def get_youtube_thumbnail_url(url: str):
    """Return the YouTube high-quality starting thumbnail image URL for a valid YouTube URL."""
    video_id = extract_youtube_video_id(url)
    if video_id:
        return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"
    return None


def calculate_module_progress_percent(progress_row) -> int:
    """Compute integer completion percentage (0-100) from a module_progress record."""
    if not progress_row:
        return 0
    status = progress_row.get("progress_status") or "not_started"
    if status == "completed":
        return 100
    if status == "not_started":
        return 0
    watched = int(progress_row.get("video_watched_seconds") or 0)
    duration = int(progress_row.get("video_duration_seconds") or 0)
    if duration > 0 and watched > 0:
        pct = round((watched / duration) * 100)
        return max(1, min(99, pct))
    return 0


SIMPLE_MODULE_SUBTITLES = {
    "spotting-email-phishing-red-flags": {
        "en": [
            "1. Always check the full sender email address, not just the display name.",
            "2. Watch out for urgent warnings like 'Your account will close in 2 hours'.",
            "3. Hover over links before clicking to verify the real website address.",
            "4. Never open unexpected .zip, .html, or macro attachments.",
        ],
        "hi": [
            "1. हमेशा भेजने वाले का पूरा ईमेल पता (domain) जांचें, सिर्फ नाम देखकर भरोसा न करें।",
            "2. 'आपका खाता 2 घंटे में बंद हो जाएगा' जैसी जल्दबाज़ी भरी चेतावनियों से सावधान रहें।",
            "3. किसी भी लिंक पर क्लिक करने से पहले माउस ले जाकर असली वेबसाइट का पता देखें।",
            "4. अनजान .zip, .html या संदिग्ध फाइल अटैचमेंट कभी न खोलें।",
        ],
    },
    "banking-upi-kyc-fraud-defense": {
        "en": [
            "1. You NEVER enter a UPI PIN or scan a QR code to receive money.",
            "2. Entering your UPI PIN always sends money OUT of your bank account.",
            "3. Banks never ask you to install AnyDesk, TeamViewer, or QuickSupport for KYC.",
            "4. If scammed, immediately call cyber helpline 1930 or visit cybercrime.gov.in.",
        ],
        "hi": [
            "1. पैसे प्राप्त (Receive) करने के लिए कभी भी UPI PIN नहीं डालना पड़ता और न ही QR स्कैन करना होता है।",
            "2. UPI PIN डालने से हमेशा आपके खाते से पैसे कटते (Send) हैं।",
            "3. कोई भी बैंक KYC अपडेट के लिए AnyDesk या QuickSupport ऐप इंस्टॉल करने को नहीं कहता।",
            "4. धोखाधड़ी होने पर तुरंत हेल्पलाइन नंबर 1930 पर कॉल करें या cybercrime.gov.in पर रिपोर्ट करें।",
        ],
    },
    "sms-smishing-fake-alerts": {
        "en": [
            "1. Scammers send fake SMS about electricity cutoff, tax refunds, or prizes.",
            "2. Avoid clicking shortened links (bit.ly, tinyurl) from unknown numbers.",
            "3. Verify bills or offers only inside the official company app or website.",
            "4. Block and report suspicious SMS senders right away.",
        ],
        "hi": [
            "1. ठग बिजली कटने, रिफंड या लॉटरी के नाम पर नकली SMS भेजते हैं।",
            "2. अनजान नंबर से आए छोटे लिंक (bit.ly, tinyurl) पर कभी क्लिक न करें।",
            "3. किसी भी बिल या ऑफर की जांच केवल आधिकारिक ऐप या वेबसाइट पर जाकर ही करें।",
            "4. संदिग्ध SMS भेजने वाले नंबर को तुरंत ब्लॉक और रिपोर्ट करें।",
        ],
    },
    "qr-code-quishing-scam-awareness": {
        "en": [
            "1. QR codes hide the destination URL until scanned.",
            "2. Check if a fake QR sticker is pasted over a shop's real QR code.",
            "3. Always verify the receiver's registered name before entering your PIN.",
            "4. Never scan a QR code sent in an email asking you to log in.",
        ],
        "hi": [
            "1. QR कोड के पीछे छुपा लिंक स्कैन करने से पहले दिखाई नहीं देता।",
            "2. दुकान या पार्किंग पर देखें कि असली QR के ऊपर कोई नकली स्टिकर तो नहीं चिपका।",
            "3. PIN डालने से पहले पेमेंट ऐप में दिखने वाला सही नाम जरूर जांचें।",
            "4. ईमेल या चैट में आए अनजान QR कोड को लॉगिन करने के लिए स्कैन न करें।",
        ],
    },
    "delivery-courier-tracking-scams": {
        "en": [
            "1. Fake parcel messages ask for small redelivery fees (Rs. 10-50) to steal card details.",
            "2. Never download .apk tracking apps sent via SMS or WhatsApp.",
            "3. Track orders only inside the official shopping app or courier website.",
        ],
        "hi": [
            "1. फर्जी पार्सल मैसेज में ₹10-₹50 फीस मांगकर कार्ड और OTP की जानकारी चुराई जाती है।",
            "2. SMS या WhatsApp पर भेजी गई कोई भी .apk फाइल डाउनलोड न करें।",
            "3. अपने ऑर्डर की जानकारी केवल आधिकारिक शॉपिंग ऐप या कूरियर वेबसाइट पर ही देखें।",
        ],
    },
    "phone-call-vishing-impersonation": {
        "en": [
            "1. Police or CBI never conduct 'Digital Arrest' or take money over video calls.",
            "2. Caller IDs can be faked—never share OTPs or PINs on any phone call.",
            "3. Hang up immediately and call your bank or organization's official helpline.",
        ],
        "hi": [
            "1. पुलिस या सरकारी अधिकारी कभी भी वीडियो कॉल पर 'डिजिटल अरेस्ट' नहीं करते और न पैसे मांगते हैं।",
            "2. कॉलर ID नकली हो सकती है—फोन कॉल पर कभी भी OTP या PIN न बताएं।",
            "3. घबराएं नहीं, कॉल काटें और खुद बैंक के आधिकारिक नंबर पर संपर्क करें।",
        ],
    },
    "social-media-account-takeover": {
        "en": [
            "1. Never share SMS password-reset links or screenshots even with friends.",
            "2. Real platforms never warn you about account deletion via random DMs.",
            "3. Use an Authenticator app for 2FA and check active logged-in devices regularly.",
        ],
        "hi": [
            "1. अपने फोन पर आया पासवर्ड रीसेट लिंक या OTP किसी दोस्त को भी न भेजें।",
            "2. इंस्टाग्राम या फेसबुक कभी भी DM भेजकर अकाउंट बंद होने की धमकी नहीं देते।",
            "3. सुरक्षा के लिए Authenticator App 2FA चालू करें और लॉगिन डिवाइस जांचते रहें।",
        ],
    },
    "spear-phishing-and-bec-defense": {
        "en": [
            "1. Attackers pretend to be a CEO or vendor requesting urgent gift cards or bank changes.",
            "2. Check both the From and Reply-To email domain carefully.",
            "3. Confirm any payment or bank-detail change over a trusted phone call.",
        ],
        "hi": [
            "1. ठग बॉस या सप्लायर बनकर तुरंत गिफ्ट कार्ड या बैंक खाता बदलने का ईमेल भेजते हैं।",
            "2. ईमेल में From और Reply-To का असली डोमेन ध्यान से जांचें।",
            "3. पैसे या बैंक खाता बदलने से पहले पुराने विश्वसनीय फोन नंबर पर बात करके पुष्टि करें।",
        ],
    },
    "fake-job-offers-work-from-home-scams": {
        "en": [
            "1. Real employers never ask you to pay deposits or buy tasks to earn salary.",
            "2. Be cautious of Telegram/WhatsApp groups promising easy money for liking videos.",
            "3. Verify job offers on the company's official careers website.",
        ],
        "hi": [
            "1. असली कंपनियां नौकरी देने के लिए कभी पैसे जमा करने या रिचार्ज करने को नहीं कहतीं।",
            "2. वीडियो लाइक करने या टास्क पूरे करने पर मोटी कमाई वाले Telegram/WhatsApp ऑफर्स से बचें।",
            "3. नौकरी के ऑफर की जांच हमेशा कंपनी की आधिकारिक वेबसाइट पर करें।",
        ],
    },
    "remote-access-fake-tech-support": {
        "en": [
            "1. Microsoft, Apple, or Google never show virus popups with a phone number to call.",
            "2. Press Alt+F4 or use Task Manager to close fake full-screen browser warnings.",
            "3. Never grant AnyDesk/TeamViewer access to unknown tech support callers.",
        ],
        "hi": [
            "1. Microsoft, Apple या Google कभी भी स्क्रीन पर वायरस की चेतावनी और फोन नंबर नहीं दिखाते।",
            "2. ऐसी नकली स्क्रीन बंद करने के लिए Alt+F4 दबाएं या Task Manager से ब्राउज़र बंद करें।",
            "3. किसी भी अनजान टेक सपोर्ट कॉलर को AnyDesk या TeamViewer का एक्सेस न दें।",
        ],
    },
}


def get_module_subtitles(slug: str):
    """Return simple beginner-friendly English and Hindi subtitle takeaways for a module."""
    return SIMPLE_MODULE_SUBTITLES.get(slug, {
        "en": [
            "1. Pause and verify unexpected requests before clicking links or sharing information.",
            "2. Never share passwords, OTPs, or UPI PINs with anyone.",
        ],
        "hi": [
            "1. किसी भी अनजान लिंक पर क्लिक करने या जानकारी साझा करने से पहले जांच जरूर करें।",
            "2. अपना पासवर्ड, OTP या UPI PIN कभी किसी के साथ साझा न करें।",
        ],
    })


def validate_module_input(form_data):
    """
    Validate admin create/edit learning module form data.
    Returns: (is_valid: bool, errors: list[str], cleaned: dict)
    """
    title = (form_data.get("title") or "").strip()
    raw_slug = (form_data.get("slug") or "").strip()
    fraud_category = (form_data.get("fraud_category") or "").strip()
    short_description = (form_data.get("short_description") or "").strip()
    learning_content = (form_data.get("learning_content") or "").strip()
    youtube_url = (form_data.get("youtube_url") or "").strip()
    youtube_url_hindi = (form_data.get("youtube_url_hindi") or "").strip()
    est_raw = (form_data.get("estimated_minutes") or "").strip()
    visibility = (form_data.get("visibility") or "public").strip()
    status = (form_data.get("status") or "draft").strip()

    errors = []

    if len(title) < 3 or len(title) > 160:
        errors.append("Module title must be between 3 and 160 characters.")

    if fraud_category not in FRAUD_CATEGORY_MAP:
        errors.append("Please select a valid fraud category.")

    if len(short_description) > 500:
        errors.append("Short description cannot exceed 500 characters.")

    if len(learning_content) < 20:
        errors.append("Learning content must be at least 20 characters long.")

    if youtube_url and not extract_youtube_embed_url(youtube_url):
        errors.append("English YouTube URL must be a valid youtube.com or youtu.be video link.")

    if youtube_url_hindi and not extract_youtube_embed_url(youtube_url_hindi):
        errors.append("Hindi YouTube URL must be a valid youtube.com or youtu.be video link.")

    estimated_minutes = None
    if est_raw:
        try:
            estimated_minutes = int(est_raw)
            if estimated_minutes < 1 or estimated_minutes > 600:
                errors.append("Estimated minutes must be between 1 and 600.")
        except ValueError:
            errors.append("Estimated minutes must be a whole number.")

    if visibility not in VISIBILITY_MAP:
        errors.append("Invalid visibility option.")

    if status not in STATUS_MAP:
        errors.append("Invalid module status.")

    cleaned = {
        "title": title,
        "slug_source": raw_slug or title,
        "fraud_category": fraud_category,
        "short_description": short_description or None,
        "learning_content": learning_content,
        "youtube_url": youtube_url or None,
        "youtube_url_hindi": youtube_url_hindi or None,
        "estimated_minutes": estimated_minutes,
        "visibility": visibility,
        "status": status,
    }
    return (len(errors) == 0), errors, cleaned


def format_learning_content(raw_text: str) -> Markup:
    """
    Safely render structured plain-text learning content into clean HTML.
    Supports '## Heading', '- bullet', and normal paragraphs while escaping all HTML.
    """
    if not raw_text:
        return Markup("")

    blocks = []
    list_items = []

    def flush_list():
        if list_items:
            items_html = "".join(f"<li>{item}</li>" for item in list_items)
            blocks.append(f'<ul class="mb-3">{items_html}</ul>')
            list_items.clear()

    for line in raw_text.replace("\r\n", "\n").split("\n"):
        stripped = line.strip()
        if not stripped:
            flush_list()
            continue

        if stripped.startswith("### "):
            flush_list()
            blocks.append(f'<h5 class="fw-semibold mt-4 mb-2">{escape(stripped[4:])}</h5>')
        elif stripped.startswith("## "):
            flush_list()
            blocks.append(f'<h4 class="fw-bold mt-4 mb-2 text-primary">{escape(stripped[3:])}</h4>')
        elif stripped.startswith("- ") or stripped.startswith("* "):
            list_items.append(str(escape(stripped[2:].strip())))
        else:
            flush_list()
            blocks.append(f'<p class="mb-3 lh-lg">{escape(stripped)}</p>')

    flush_list()
    return Markup("\n".join(blocks))


def log_audit(cursor, user_id, action: str, module_name: str, description: str = None):
    """Insert an entry into audit_logs using an active DB cursor."""
    cursor.execute(
        """
        INSERT INTO audit_logs (user_id, action, module_name, description)
        VALUES (%s, %s, %s, %s)
        """,
        (user_id, action[:120], module_name[:100], description),
    )
