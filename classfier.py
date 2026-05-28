import json
import re
from openai import OpenAI
from dotenv import load_dotenv
import os
from pydantic import BaseModel

load_dotenv()

client = OpenAI(
    api_key = os.getenv("OPENAI_API_KEY")
)
# ---------------------------------------------------
# RULE-BASED FILTERS
# ---------------------------------------------------

NO_REPLY_SENDERS = [
    "noreply@",
    "no-reply@",
    "donotreply@",
]

NEWSLETTER_DOMAINS = [
    "nytimes.com",
    "substack.com",
    "mailchimpapp.net",
    "constantcontact.com",
]

MARKETING_KEYWORDS = [
    "unsubscribe",
    "view in browser",
    "manage preferences",
    "weekly digest",
    "daily briefing",
    "sale ends",
    "limited time offer",
]

AUTO_NOTIFICATION_KEYWORDS = [
    "receipt",
    "invoice",
    "verification code",
    "security alert",
    "password reset",
    "tracking number",
]

RESPONSE_TRIGGER_PHRASES = [
    "let me know",
    "looking forward",
    "would love to hear",
    "can we schedule",
    "please respond",
    "would you be interested",
]


# ---------------------------------------------------
# HELPERS
# ---------------------------------------------------

def normalize(text: str) -> str:
    return text.lower().strip()


def contains_any(text: str, patterns: list[str]) -> bool:
    return any(pattern in text for pattern in patterns)


def clean_email_body(body: str) -> str:
    """
    Removes quoted threads and excess whitespace.
    """

    # Remove quoted replies
    body = re.split(r"On .* wrote:", body)[0]

    # Collapse whitespace
    body = re.sub(r"\s+", " ", body)

    return body.strip()


# ---------------------------------------------------
# MAIN CLASSIFIER
# ---------------------------------------------------

class classifyResponse(BaseModel):
    needs_response:bool
    category:str
    reason:str


def classify_email(sender: str, subject: str, body: str) -> dict:

    sender = normalize(sender)
    subject = normalize(subject)
    body = clean_email_body(normalize(body))

    combined = f"{subject} {body}"

    # ---------------------------------------------------
    # GUARDRAIL 1:
    # Ignore no-reply senders
    # ---------------------------------------------------

    if any(x in sender for x in NO_REPLY_SENDERS):
        return {
            "needs_response": False,
            "category": "automated",
            "reason": "No-reply sender detected",
            "used_llm": False,
        }

    # ---------------------------------------------------
    # GUARDRAIL 2:
    # Ignore newsletters
    # ---------------------------------------------------

    if contains_any(sender, NEWSLETTER_DOMAINS):
        return {
            "needs_response": False,
            "category": "newsletter",
            "reason": "Known newsletter sender",
            "used_llm": False,
        }

    # ---------------------------------------------------
    # GUARDRAIL 3:
    # Ignore marketing emails
    # ---------------------------------------------------

    if contains_any(combined, MARKETING_KEYWORDS):
        return {
            "needs_response": False,
            "category": "marketing",
            "reason": "Marketing language detected",
            "used_llm": False,
        }

    # ---------------------------------------------------
    # GUARDRAIL 4:
    # Ignore transactional notifications
    # ---------------------------------------------------

    if contains_any(combined, AUTO_NOTIFICATION_KEYWORDS):
        return {
            "needs_response": False,
            "category": "notification",
            "reason": "Transactional notification detected",
            "used_llm": False,
        }


    # ---------------------------------------------------
    # LLM FALLBACK
    # ONLY USED FOR AMBIGUOUS EMAILS
    # ---------------------------------------------------

    response = client.responses.parse(
        model="gpt-4.1-mini",
        temperature=0,
        input=f"""
You are an email triage classifier.

Your task:
Determine whether the sender reasonably expects a response.


EMAIL:

From: {sender}

Subject: {subject}

Body:
{body}
""", text_format = classifyResponse)


    parsed = response.output_parsed
    return {
        "needs_response": parsed.needs_response,
        "category": parsed.category,
        "reason": parsed.reason,
        "used_llm": True,
    }


