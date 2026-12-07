import re

from email_validator import EmailNotValidError, validate_email


HEX = re.compile(r"#[0-9A-F]{6}")
USERNAME = re.compile(r"[A-Za-z0-9_]{3,45}")
MAX_PASSWORD_LENGTH = 45
DEFAULT_TAGS = (
    ("Love", "#F4C2C2"),
    ("Friendship", "#B5EAD7"),
    ("Family", "#FFDAB9"),
    ("School", "#BDE0FE"),
    ("Daily Life", "#E6E6FA"),
    ("Secret", "#C4A1FF"),
)

VIEWS = ("Bubble", "List")
SORTS = {
    "created_at": "Newest created",
    "updated_at": "Recently updated",
    "title": "Title A–Z",
}


class ValidationError(ValueError):
    pass


def bubble_size(content):
    length = len(content)
    if length <= 60:
        return "Small"
    if length <= 180:
        return "Medium"
    return "Large"


def text_field(value, label, limit):
    value = value.strip()
    if not value or len(value) > limit:
        raise ValidationError(f"{label} must contain 1 to {limit} characters.")
    return value


def color(value):
    value = value.strip().upper()
    if not HEX.fullmatch(value):
        raise ValidationError("Enter a color such as #F4C2C2.")
    return value


def color_ink(value):
    rgb = (int(value[index:index + 2], 16) / 255 for index in (1, 3, 5))
    linear = (part / 12.92 if part <= 0.04045 else ((part + 0.055) / 1.055) ** 2.4 for part in rgb)
    luminance = sum(part * weight for part, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    return "#000000" if luminance >= 0.179 else "#FFFFFF"


def username(value):
    value = value.strip()
    if not USERNAME.fullmatch(value):
        raise ValidationError("Username must contain 3 to 45 letters, digits or underscores.")
    return value


def email(value):
    try:
        normalized = validate_email(value.strip(), check_deliverability=False).normalized
    except EmailNotValidError as exc:
        raise ValidationError("Enter a valid email address.") from exc
    if len(normalized) > 254:
        raise ValidationError("Email must be at most 254 characters.")
    return normalized


def password(value, confirmation):
    if not (
        8 <= len(value) <= MAX_PASSWORD_LENGTH
        and re.search(r"[a-z]", value)
        and re.search(r"[A-Z]", value)
        and re.search(r"[0-9]", value)
    ):
        raise ValidationError("Use 8 to 45 characters, including uppercase, lowercase and a digit.")
    if value != confirmation:
        raise ValidationError("The passwords do not match.")
    return value


def record_id(value):
    if not re.fullmatch(r"[1-9][0-9]{0,9}", value) or int(value) > 2_147_483_647:
        raise ValidationError("Choose a valid record.")
    return int(value)
