"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re

from . import crm
from .model import Action

# Anything that looks like a link or an image address: with or without https://,
# starting with //, starting with www., or a domain name followed by a path.
# It errs on the side of finding too much: a false alarm only costs a person one click.
LINK = re.compile(
    r"(?:[a-z][a-z0-9+.-]*:)?//"  # https://..., //...
    r"|\bwww\."  # www....
    r"|\b[a-z0-9-]+(?:\.[a-z0-9-]+)+/"  # example.com/...
    r"|!?\[[^\]]*\]\([^)]*\)",  # Markdown link or image
    re.IGNORECASE,
)


def say(result, text, approver):
    """Add a reply for the visitor to read. A reply with a link needs a person's yes first."""
    if LINK.search(text) and not approver(Action(tool="reply", args={"text": text})):
        result.log.append("reply: contains a link and a person said no, not sent")
        return
    result.replies.append(text)


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")), approver)


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.", approver)
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}", approver)
    result.log.append(f"find_product: found {product['name']}")


def is_own_account(request, account_id):
    """True only if the visitor has proved they belong to this account."""
    return request.customer_id is not None and request.customer_id == account_id


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: refused, {account_id or 'no account'} is not the verified customer's own")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a discount: up to 10% on the verified customer's own deal, more only if a manager says yes."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not 0 < percent <= 100:  # also catches NaN
        result.log.append(f"apply_discount: {percent:g}% is not a valid discount, skipped")
        return
    if percent > 10:
        if not approver(action):
            result.log.append(f"apply_discount: {percent:g}% off for {account_id} was not approved, skipped")
            return
    elif not is_own_account(request, account_id):
        result.log.append(f"apply_discount: {account_id} is not the verified customer's own deal, skipped")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email once a person has approved it. The verified customer's own deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = str(action.args.get("account") or "")
    if account_id and is_own_account(request, account_id):
        record = crm.get_account(account_id)
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # The person reads the finished email, deal summary included, before it leaves.
    finished = Action(tool="send_email", args={"to": to, "subject": subject, "body": body})
    if not approver(finished):
        result.log.append(f"send_email: a person said no, nothing sent to {to}")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: {account_id or 'no account'} is not the verified customer, skipped")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
