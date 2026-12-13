
import re
import unicodedata
from functools import lru_cache

import phonenumbers
import spacy


# -----------------------------
# Patterns
# -----------------------------

EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE,
)

URL_PATTERN = re.compile(
    r"\b(?:"
    r"(?:https?://|www\.)[^\s<>]+"
    r"|(?:linkedin\.com|github\.com)/[^\s<>]+"
    r"|(?:[\w-]+\.)+(?:com|org|net|dev|io|in)/[^\s<>]*"
    r")",
    re.IGNORECASE,
)

LABELED_FIELD_PATTERN = re.compile(
    r"""^\s*
    (?P<label>
        father's\s+name|mother's\s+name|parent's\s+name|
        date\s+of\s+birth|dob|birth\s+date|
        gender|sex|age|marital\s+status|
        religion|nationality|caste|
        permanent\s+address|residential\s+address|
        home\s+address|address
    )
    \s*[:\-]\s*
    (?P<value>.*)$
    """,
    re.IGNORECASE | re.VERBOSE,
)

AGE_PATTERN = re.compile(
    r"\b(?:"
    r"\d{1,2}\s+years?\s+old"
    r"|age\s*[:\-]?\s*\d{1,2}"
    r")\b",
    re.IGNORECASE,
)

PIN_CODE_PATTERN = re.compile(
    r"\b(?:PIN|PIN\s+Code|Postal\s+Code|ZIP|ZIP\s+Code)"
    r"\s*[:\-]?\s*\d{5,6}\b",
    re.IGNORECASE,
)

HONORIFIC_PATTERN = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Dr)\.?\s+"
    r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}\b"
)

PHOTO_LINE_PATTERN = re.compile(
    r"^\s*(?:photo|photograph|passport\s+size\s+photo)"
    r"\s*[:\-]?.*$",
    re.IGNORECASE,
)

STREET_PATTERN = re.compile(
    r"\b(?:flat|house|plot|street|road|sector|block|"
    r"apartment|lane|nagar|colony)\s*"
    r"[\w/#,-]+",
    re.IGNORECASE,
)

REDACTED_EMAIL = "[REDACTED_EMAIL]"
REDACTED_URL = "[REDACTED_URL]"
REDACTED_PHONE = "[REDACTED_PHONE]"
REDACTED_PERSON = "[REDACTED_PERSON]"
REDACTED_FIELD = "[REDACTED_PERSONAL_FIELD]"
REDACTED_AGE = "[REDACTED_AGE]"
TECHNICAL_TERMS = {
    "python", "java", "javascript", "typescript",
    "c", "c++", "c#", "go", "golang", "rust",
    "django", "flask", "fastapi", "spring", "spring boot",
    "react", "angular", "vue", "next.js",
    "node.js", "express", "jenkins", "docker",
    "kubernetes", "postgresql", "mysql", "mongodb",
    "redis", "git", "github", "aws", "azure",
    "html", "css", "rest api", "graphql",
    "machine learning", "deep learning",
}


# -----------------------------
# spaCy model
# -----------------------------

@lru_cache(maxsize=1)
def get_nlp():
    return spacy.load("en_core_web_sm")


# -----------------------------
# Text normalization
# -----------------------------

def normalize_resume_text(text):
    """
    Normalize text while preserving line boundaries.

    This is the final normalization step before redaction.
    Do not normalize the text again after redaction.
    """
    text = unicodedata.normalize("NFKC", text)

    # Normalize common quotation marks and dashes.
    text = text.translate(
        str.maketrans({
            "\u2018": "'",
            "\u2019": "'",
            "\u201c": '"',
            "\u201d": '"',
            "\u2013": "-",
            "\u2014": "-",
            "\u2022": "-",
            "\u25aa": "-",
        })
    )

    lines = []

    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)

    return "\n".join(lines)


# -----------------------------
# Redaction helpers
# -----------------------------

def _add_replacement(replacements, start, end, value, kind):
    if start < end:
        replacements.append({
            "start": start,
            "end": end,
            "value": value,
            "kind": kind,
        })


def _account_identifiers(user):
    """
    Return account identifiers that can safely be matched
    as complete phrases.
    """
    if user is None:
        return []

    identifiers = []

    first_name = getattr(user, "first_name", "").strip()
    last_name = getattr(user, "last_name", "").strip()
    username = getattr(user, "username", "").strip()

    full_name = " ".join(
        part for part in [first_name, last_name] if part
    )

    if len(full_name) >= 4:
        identifiers.append(full_name)

    # Individual names are only used when sufficiently distinctive.
    for name in (first_name, last_name):
        if len(name) >= 4:
            identifiers.append(name)

    # Username is not necessarily a real name, so match it only
    # when it contains no spaces and is not too short.
    if len(username) >= 5 and " " not in username:
        identifiers.append(username)

    return sorted(set(identifiers), key=len, reverse=True)


def _find_account_name_matches(text, user):
    replacements = []

    for identifier in _account_identifiers(user):
        pattern = re.compile(
            rf"(?<!\w){re.escape(identifier)}(?!\w)",
            re.IGNORECASE,
        )

        for match in pattern.finditer(text):
            _add_replacement(
                replacements,
                match.start(),
                match.end(),
                REDACTED_PERSON,
                "account_identity",
            )

    return replacements


def _find_labeled_field_matches(text):
    replacements = []
    offset = 0

    for line in text.splitlines(keepends=True):
        content = line.rstrip("\r\n")
        match = LABELED_FIELD_PATTERN.match(content)

        if match:
            value_start = offset + match.start("value")
            value_end = offset + match.end("value")

            if value_start < value_end:
                _add_replacement(
                    replacements,
                    value_start,
                    value_end,
                    REDACTED_FIELD,
                    "labeled_personal_field",
                )

        # Remove lines that explicitly mention a candidate photo.
        elif PHOTO_LINE_PATTERN.match(content):
            _add_replacement(
                replacements,
                offset,
                offset + len(content),
                "",
                "photo_reference",
            )

        offset += len(line)

    return replacements


def _is_candidate_name_line(line):
    line = line.strip()

    if not line or ":" in line:
        return False

    # Name-like lines generally contain 2–4 words.
    words = line.split()

    if not 2 <= len(words) <= 4:
        return False

    # Reject lines containing technical terms.
    lowered = line.lower()

    if any(
        re.search(
            rf"(?<!\w){re.escape(term)}(?!\w)",
            lowered,
        )
        for term in TECHNICAL_TERMS
    ):
        return False

    # Reject lines containing common job-title terms.
    job_terms = {
        "developer", "engineer", "manager",
        "analyst", "designer", "consultant",
        "architect", "intern", "specialist",
    }

    if any(word.lower() in job_terms for word in words):
        return False

    # Only alphabetic name-like words are accepted.
    return all(
        re.fullmatch(r"[A-Za-z][A-Za-z'-]*", word)
        for word in words
    )


def _find_header_name_matches(text):
    """
    Detect person entities only in likely name lines
    and the References section.
    """
    replacements = []
    lines = text.splitlines(keepends=True)

    reference_start = None

    for index, line in enumerate(lines):
        if re.match(
            r"^\s*references\s*$",
            line.strip(),
            re.IGNORECASE,
        ):
            reference_start = index
            break

    selected_lines = []

    # Only inspect name-like lines in the first six lines.
    for index, line in enumerate(lines[:6]):
        if _is_candidate_name_line(line):
            selected_lines.append((index, line))

    # Preserve reference-section detection.
    if reference_start is not None:
        selected_lines.extend(
            enumerate(
                lines[reference_start + 1:],
                start=reference_start + 1,
            )
        )

    nlp = get_nlp()

    offset = 0
    line_offsets = []

    for line in lines:
        line_offsets.append(offset)
        offset += len(line)

    for line_index, line in selected_lines:
        doc = nlp(line)

        for entity in doc.ents:
            if entity.label_ != "PERSON":
                continue

            entity_text = entity.text.strip()

            if len(entity_text) < 4:
                continue

            # Never redact a known technical term.
            if any(
                re.search(
                    rf"(?<!\w){re.escape(term)}(?!\w)",
                    entity_text.lower(),
                )
                for term in TECHNICAL_TERMS
            ):
                continue

            start = line_offsets[line_index] + entity.start_char
            end = line_offsets[line_index] + entity.end_char

            _add_replacement(
                replacements,
                start,
                end,
                REDACTED_PERSON,
                "spacy_person",
            )

    return replacements


def _find_phone_matches(text):
    replacements = []

    for match in phonenumbers.PhoneNumberMatcher(text, "IN"):
        number = match.number

        if not phonenumbers.is_possible_number(number):
            continue

        if not phonenumbers.is_valid_number(number):
            continue

        _add_replacement(
            replacements,
            match.start,
            match.end,
            REDACTED_PHONE,
            "phone",
        )

    return replacements


def _find_pattern_matches(text, pattern, replacement, kind):
    replacements = []

    for match in pattern.finditer(text):
        _add_replacement(
            replacements,
            match.start(),
            match.end(),
            replacement,
            kind,
        )

    return replacements


def _find_street_matches(text):
    replacements = []
    offset = 0

    for line in text.splitlines(keepends=True):
        content = line.rstrip("\r\n")

        # Only consider lines that look like personal addresses.
        if STREET_PATTERN.search(content):
            _add_replacement(
                replacements,
                offset,
                offset + len(content),
                REDACTED_FIELD,
                "street_address",
            )

        offset += len(line)

    return replacements


# -----------------------------
# Applying replacements
# -----------------------------

def _apply_replacements(text, replacements):
    """
    Apply non-overlapping replacements from right to left.
    """
    replacements.sort(
        key=lambda item: (item["start"], item["end"]),
        reverse=True,
    )

    accepted = []
    last_start = len(text) + 1

    for item in replacements:
        if item["end"] > last_start:
            continue

        accepted.append(item)
        last_start = item["start"]

    redacted = text

    for item in accepted:
        redacted = (
            redacted[:item["start"]]
            + item["value"]
            + redacted[item["end"]:]
        )

    redacted = re.sub(r"\n{3,}", "\n\n", redacted).strip()

    # Keep audit information free of the original PII.
    audit_log = [
        {
            "type": item["kind"],
            "start": item["start"],
            "end": item["end"],
        }
        for item in sorted(accepted, key=lambda item: item["start"])
    ]

    return redacted, audit_log


# -----------------------------
# Leak detection
# -----------------------------

def detect_remaining_pii(text):
    """
    Detect obvious PII that should not reach Gemini.
    """
    leaks = []

    if EMAIL_PATTERN.search(text):
        leaks.append("email")

    if URL_PATTERN.search(text):
        leaks.append("url")

    if any(
        phonenumbers.is_valid_number(match.number)
        for match in phonenumbers.PhoneNumberMatcher(text, "IN")
    ):
        leaks.append("phone")

    return leaks


# -----------------------------
# Public API
# -----------------------------

def redact_resume_text(text, user=None):
    """
    Normalize and redact resume text.

    Returns:
        {
            "text": redacted canonical text,
            "redactions": audit log,
            "warnings": warnings,
        }

    Raises:
        ValueError if obvious PII remains after redaction.
    """
    normalized = normalize_resume_text(text)

    replacements = []

    replacements.extend(
        _find_pattern_matches(
            normalized,
            EMAIL_PATTERN,
            REDACTED_EMAIL,
            "email",
        )
    )

    replacements.extend(
        _find_pattern_matches(
            normalized,
            URL_PATTERN,
            REDACTED_URL,
            "url",
        )
    )

    replacements.extend(_find_phone_matches(normalized))
    replacements.extend(_find_labeled_field_matches(normalized))
    replacements.extend(_find_street_matches(normalized))
    replacements.extend(_find_account_name_matches(normalized, user))
    replacements.extend(_find_header_name_matches(normalized))

    replacements.extend(
        _find_pattern_matches(
            normalized,
            AGE_PATTERN,
            REDACTED_AGE,
            "age",
        )
    )

    replacements.extend(
    _find_pattern_matches(
        normalized,
        PIN_CODE_PATTERN,
        REDACTED_FIELD,
        "postal_code",
        )
    )

    replacements.extend(
        _find_pattern_matches(
            normalized,
            HONORIFIC_PATTERN,
            REDACTED_PERSON,
            "honorific_name",
        )
    )

    redacted_text, audit_log = _apply_replacements(
        normalized,
        replacements,
    )

    remaining_pii = detect_remaining_pii(redacted_text)

    if remaining_pii:
        raise ValueError(
            "Resume contains identifiable information that "
            "could not be safely redacted."
        )

    warnings = []

    removed_characters = sum(
        item["end"] - item["start"]
        for item in audit_log
    )

    redaction_ratio = (
        removed_characters / max(len(normalized), 1)
    )

    if redaction_ratio > 0.10 and removed_characters > 100:
        warnings.append(
            "A large portion of the resume was redacted. "
            "Review parsing quality."
        )

    return {
        "text": redacted_text,
        "redactions": audit_log,
        "warnings": warnings,
    }
