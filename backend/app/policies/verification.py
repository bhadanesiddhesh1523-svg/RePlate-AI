"""Pure verification transition and upload validation rules (no I/O)."""

ALLOWED_ORG_TRANSITIONS: dict[str, frozenset[str]] = {
    "draft": frozenset({"submitted"}),
    "submitted": frozenset({"approved", "rejected"}),
    "approved": frozenset({"suspended"}),
    "rejected": frozenset({"submitted"}),
    "suspended": frozenset({"submitted"}),
}

ALLOWED_VOLUNTEER_TRANSITIONS: dict[str, frozenset[str]] = {
    "pending": frozenset({"approved", "rejected"}),
    "approved": frozenset({"suspended"}),
}

ALLOWED_VERIFICATION_MIME_TYPES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "image/jpeg",
        "image/png",
        "image/webp",
    }
)

MAX_VERIFICATION_DOC_BYTES = 10 * 1024 * 1024  # 10 MB


def can_transition_org_status(from_status: str, to_status: str) -> bool:
    """Return True if organization verification transition is permitted."""
    return to_status in ALLOWED_ORG_TRANSITIONS.get(from_status, frozenset())


def can_transition_volunteer_status(from_status: str, to_status: str) -> bool:
    """Return True if volunteer verification transition is permitted."""
    return to_status in ALLOWED_VOLUNTEER_TRANSITIONS.get(from_status, frozenset())


def is_org_approved(verification_status: str) -> bool:
    """Only approved organizations may access restricted donor/NGO workflows."""
    return verification_status == "approved"


def validate_verification_document(content_type: str, size_bytes: int) -> tuple[bool, str | None]:
    """Validate verification document MIME type and size limit."""
    if content_type not in ALLOWED_VERIFICATION_MIME_TYPES:
        return False, "Unsupported document type. Upload PDF, JPEG, PNG, or WebP."
    if size_bytes <= 0 or size_bytes > MAX_VERIFICATION_DOC_BYTES:
        return False, "Document size must be between 1 byte and 10 MB."
    return True, None
