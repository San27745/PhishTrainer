import re
from email_validator import validate_email, EmailNotValidError, EmailUndeliverableError

# Known disposable, temporary, and dummy email domains
DISPOSABLE_EMAIL_DOMAINS = {
    "mailinator.com", "mailinator.net", "mailinator.org",
    "guerrillamail.com", "guerrillamail.org", "guerrillamail.net", "guerrillamail.biz",
    "sharklasers.com", "grr.la", "pokemail.net",
    "tempmail.com", "temp-mail.org", "temp-mail.io", "tempmailo.com", "tempr.email",
    "tmpmail.org", "tmpmail.net", "mytemp.email",
    "10minutemail.com", "10minutemail.net", "10minemail.com",
    "yopmail.com", "yopmail.fr", "yopmail.net",
    "trashmail.com", "trashmail.net", "trashmail.org",
    "fakeinbox.com", "fakemail.net", "fakemailgenerator.com", "mailfake.com",
    "throwawaymail.com", "getnada.com", "nada.email", "dispostable.com",
    "maildrop.cc", "mohmal.com", "mintemail.com", "emailondeck.com",
    "burnermail.io", "mailnesia.com", "spamgourmet.com", "dropmail.me",
    "inboxkitten.com", "moakt.com", "harakirimail.com", "mailcatch.com",
    "getairmail.com", "anonbox.net", "mailnull.com", "spam4.me",
    "discard.email", "tempinbox.com", "instantemailaddress.com",
    "example.com", "example.org", "example.net",
    "test.com", "fake.com", "dummy.com", "invalid.com", "sample.com",
    "localhost", "localhost.localdomain",
}

RESERVED_TLDS = (".local", ".localhost", ".test", ".invalid", ".example")

COMMON_DOMAIN_TYPOS = {
    "gmial.com": "gmail.com",
    "gmal.com": "gmail.com",
    "gamil.com": "gmail.com",
    "gnail.com": "gmail.com",
    "gmail.con": "gmail.com",
    "gmail.co": "gmail.com",
    "gmaill.com": "gmail.com",
    "yaho.com": "yahoo.com",
    "yahooo.com": "yahoo.com",
    "yhoo.com": "yahoo.com",
    "hotmal.com": "hotmail.com",
    "hotmai.com": "hotmail.com",
    "outlok.com": "outlook.com",
    "outllok.com": "outlook.com",
}

FAKE_LOCAL_PARTS = {
    "fake", "fakemail", "test", "testing", "dummy", "temp", "tempmail",
    "asdf", "asdfgh", "qwerty", "zxcvbn", "1234", "12345", "123456",
    "abc", "abcd", "xyz", "none", "null", "noreply", "no-reply",
    "spam", "junk", "trash", "sample", "demo", "na", "aa", "bb", "xx",
}

GMAIL_DOMAINS = {"gmail.com", "googlemail.com"}


def _is_disposable_domain(domain: str) -> bool:
    if domain in DISPOSABLE_EMAIL_DOMAINS:
        return True
    if any(domain.endswith(tld) for tld in RESERVED_TLDS):
        return True
    return any(domain.endswith(f".{d}") for d in DISPOSABLE_EMAIL_DOMAINS)


def validate_real_email(email: str):
    """
    Strictly validate an email address against syntax, fake/disposable domains,
    common typos, impossible provider patterns (e.g. <6 char Gmail usernames),
    and live DNS MX deliverability.
    Returns: (is_valid: bool, error_message: str | None, normalized_email: str)
    """
    raw = (email or "").strip().lower()

    if not raw:
        return False, "Email address is required.", raw

    if len(raw) > 190:
        return False, "Email address is too long (maximum 190 characters).", raw

    # 1. Syntax check first
    try:
        syntax_info = validate_email(raw, check_deliverability=False)
        normalized_email = syntax_info.normalized.lower()
    except EmailNotValidError:
        return False, "Please enter a valid email address (e.g. name@gmail.com).", raw

    local_part, domain = normalized_email.rsplit("@", 1)
    base_local = local_part.split("+", 1)[0]

    # 2. Common domain typos
    if domain in COMMON_DOMAIN_TYPOS:
        suggested = COMMON_DOMAIN_TYPOS[domain]
        return (
            False,
            f"Do not use a fake or mistyped email domain. Did you mean '@{suggested}'?",
            normalized_email,
        )

    # 3. Disposable / temporary / fake domains
    if _is_disposable_domain(domain):
        return (
            False,
            "Do not use a fake or temporary mail account. Please enter your real email address.",
            normalized_email,
        )

    # 4. Obvious fake local-part checks
    if base_local in FAKE_LOCAL_PARTS or (len(set(base_local)) == 1 and len(base_local) >= 2):
        return (
            False,
            "Do not use a fake mail account. Please enter your real personal or work email address.",
            normalized_email,
        )

    # 5. Provider-specific validity (Gmail usernames require >= 6 chars excluding dots)
    if domain in GMAIL_DOMAINS:
        gmail_username = base_local.replace(".", "")
        if len(gmail_username) < 6 or not re.match(r"^[a-z0-9]+$", gmail_username):
            return (
                False,
                "Do not use a fake mail account. Real Gmail addresses have at least 6 characters before @gmail.com.",
                normalized_email,
            )

    # 6. Live DNS MX / deliverability check (no silent pass for non-existent domains)
    try:
        deliverable_info = validate_email(normalized_email, check_deliverability=True)
        normalized_email = deliverable_info.normalized.lower()
    except EmailUndeliverableError:
        return (
            False,
            "This email domain does not exist or cannot receive mail. Do not use a fake mail account.",
            normalized_email,
        )
    except EmailNotValidError as exc:
        return False, f"Invalid email address: {exc}", normalized_email

    return True, None, normalized_email


def validate_registration_fields(name: str, email: str, password: str, confirm_password: str):
    """
    Validate user registration inputs and return per-field errors for inline form display.
    Returns: (is_valid: bool, errors: dict[str, str], normalized_email: str)
    """
    name = (name or "").strip()
    email = (email or "").strip().lower()
    errors = {}

    if not name:
        errors["name"] = "Full Name is required."
    elif len(name) < 2 or len(name) > 100:
        errors["name"] = "Full Name must be between 2 and 100 characters."

    if not password:
        errors["password"] = "Password is required."
    elif len(password) < 6:
        errors["password"] = "Password must be at least 6 characters long."

    if not confirm_password:
        errors["confirm_password"] = "Please confirm your password."
    elif password and password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."

    normalized_email = email
    if not email:
        errors["email"] = "Email address is required."
    elif len(email) > 190:
        errors["email"] = "Email address is too long (maximum 190 characters)."
    else:
        is_valid_email, email_err, normalized_email = validate_real_email(email)
        if not is_valid_email:
            errors["email"] = email_err

    return (len(errors) == 0), errors, normalized_email


def validate_registration_input(name: str, email: str, password: str, confirm_password: str):
    """
    Validate user registration inputs.
    Returns: (is_valid: bool, error_message: str or None, normalized_email: str)
    """
    is_valid, errors, normalized_email = validate_registration_fields(
        name, email, password, confirm_password
    )
    if is_valid:
        return True, None, normalized_email

    for field in ("name", "password", "confirm_password", "email"):
        if field in errors:
            return False, errors[field], normalized_email

    first_err = next(iter(errors.values()))
    return False, first_err, normalized_email
