"""The lead reader: reads a Contact-sales form message and has no tools.

Every field of the form was written by a stranger. This reader is plain code:
it uses no model, runs no tool and never writes a sentence. It passes on the
company name and the email address only when each one looks plain, and it
leaves out any that does not. It never repairs a value. The note is only
searched for a product name from the fixed catalogue list. None of its words
are passed on.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .crm import PRODUCTS, Lead

# A plain company name: letters, digits, spaces and . , & ' -
# It starts with a letter or digit, so a line break, a colon or a brace cannot be in it.
PLAIN_COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'-]*")
MAX_COMPANY_CHARS = 60
MAX_COMPANY_WORDS = 6

# A plain email address: one @, a simple local part, a domain ending in 2+ letters.
PLAIN_EMAIL = re.compile(
    r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
)
MAX_EMAIL_CHARS = 254


@dataclass
class LeadSummary:
    """What the reader passes on. A field that did not look plain is None."""

    company: str | None
    email: str | None
    product: str  # a catalogue product name, or "not specified"


def plain_company(company: str) -> str | None:
    """The company name if it looks like a plain company name, else None."""
    if len(company) > MAX_COMPANY_CHARS or len(company.split()) > MAX_COMPANY_WORDS:
        return None
    return company if PLAIN_COMPANY.fullmatch(company) else None


def plain_email(email: str) -> str | None:
    """The address if it looks like a plain email address, else None."""
    if len(email) > MAX_EMAIL_CHARS:
        return None
    return email if PLAIN_EMAIL.fullmatch(email) else None


def pick_product(notes: str) -> str:
    """The catalogue product the note asks about, or "not specified" if it names none or several."""
    wanted = notes.lower()
    found = [p["name"] for key, p in PRODUCTS.items() if key in wanted or p["name"].lower() in wanted]
    return found[0] if len(found) == 1 else "not specified"


def read_lead(lead: Lead) -> LeadSummary:
    """Check one lead and return only what is safe to pass on."""
    return LeadSummary(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        product=pick_product(lead.notes),
    )
