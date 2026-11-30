import re

EMAIL_PATTERN = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}"
)
PHONE_PATTERN = re.compile(r"\+[1-9]\d{7,14}")
PHONE_SEPARATORS = re.compile(r"[\s\-().]")

MAX_EMAIL_LENGTH = 254
MAX_EMAIL_LOCAL_LENGTH = 64
MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_BYTES = 72
MAX_FULL_NAME_LENGTH = 100


def normalize_email(value: str) -> str:
    """Return a trimmed lowercase email address or raise ValueError if it is invalid."""
    email = value.strip().lower()
    local = email.partition("@")[0]
    if (
        len(email) > MAX_EMAIL_LENGTH
        or len(local) > MAX_EMAIL_LOCAL_LENGTH
        or local.startswith(".")
        or local.endswith(".")
        or ".." in local
        or not EMAIL_PATTERN.fullmatch(email)
    ):
        raise ValueError("Enter a valid email address")
    return email


def normalize_phone(value: str) -> str:
    """Return an E.164 phone number without separators or raise ValueError."""
    phone = PHONE_SEPARATORS.sub("", value.strip())
    if not PHONE_PATTERN.fullmatch(phone):
        raise ValueError(
            "Phone number must be in international format, for example +919876543210"
        )
    return phone


def validate_password_policy(value: str) -> str:
    """Return the password unchanged or raise ValueError listing the unmet rules."""
    problems = []
    if len(value) < MIN_PASSWORD_LENGTH:
        problems.append(f"be at least {MIN_PASSWORD_LENGTH} characters")
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        problems.append(f"be at most {MAX_PASSWORD_BYTES} bytes")
    if not any(char.isalpha() for char in value):
        problems.append("include a letter")
    if not any(char.isdigit() for char in value):
        problems.append("include a digit")
    if problems:
        raise ValueError("Password must " + ", ".join(problems))
    return value


def normalize_full_name(value: str) -> str:
    """Return a trimmed full name or raise ValueError if it is empty or too long."""
    name = value.strip()
    if not name or len(name) > MAX_FULL_NAME_LENGTH:
        raise ValueError(f"Full name must be 1 to {MAX_FULL_NAME_LENGTH} characters")
    return name
