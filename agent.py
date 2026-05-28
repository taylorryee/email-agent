from googleapiclient.discovery import build
from openai import OpenAI
from dotenv import load_dotenv
from email_tools import get_latest_emails,authenticate
from classfier import classify_email
from email.mime.text import MIMEText

import base64
import os
import re
from time import sleep


# ---------------------------------------------------
# HELPERS
# ---------------------------------------------------

def extract_email_address(sender):

    """
    Converts:
    'John Smith <john@gmail.com>'
    ->
    'john@gmail.com'
    """

    match = re.search(r"<(.+?)>", sender)

    if match:
        return match.group(1)

    return sender


# ---------------------------------------------------
# CREATE THREADED GMAIL REPLY DRAFT
# ---------------------------------------------------

def create_reply_draft(
    service,
    original_email,
    reply_text
):

    message = MIMEText(reply_text)

    message["to"] = extract_email_address(
        original_email["from"]
    )

    message["subject"] = f"Re: {original_email['subject']}"

    # IMPORTANT:
    # These headers make Gmail thread properly

    message["In-Reply-To"] = original_email["message_id"]

    message["References"] = original_email["message_id"]

    raw_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode()

    draft_body = {
        "message": {
            "raw": raw_message,

            # IMPORTANT:
            # Attach to Gmail thread
            "threadId": original_email["thread_id"]
        }
    }

    draft = service.users().drafts().create(
        userId="me",
        body=draft_body
    ).execute()

    return draft


# ---------------------------------------------------
# MAIN LOOP
# ---------------------------------------------------

def main():

    creds = authenticate()

    service = build(
        'gmail',
        'v1',
        credentials=creds
    )

    load_dotenv()

    openai = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY")
    )

    # Prevent processing same email repeatedly
    processed_ids = set()

    while True:

        emails = get_latest_emails(service)

        if not emails:
            print("No emails found")
            sleep(30)
            continue

        email = emails[0]

        # -----------------------------------------
        # SKIP ALREADY PROCESSED EMAILS
        # -----------------------------------------

        if email["id"] in processed_ids:
            print("Already processed")
            sleep(30)
            continue

        processed_ids.add(email["id"])

        # -----------------------------------------
        # CLASSIFY EMAIL
        # -----------------------------------------

        classified = classify_email(
            email["from"],
            email["subject"],
            email["body"]
        )

        print("\nCLASSIFICATION:")
        print(classified)

        # -----------------------------------------
        # ONLY REPLY IF NEEDED
        # -----------------------------------------

        if not classified["needs_response"]:

            print("No response needed")

            sleep(30)
            continue

        # -----------------------------------------
        # GENERATE REPLY
        # -----------------------------------------

        response = openai.responses.create(

            model="gpt-4.1-mini",

            input=f"""
You are an email assistant.

Write a concise, professional, and friendly reply.

Do NOT include a subject line.

EMAIL:
{email["body"]}
"""
        )

        reply_text = response.output_text

        print("\nGENERATED REPLY:\n")
        print(reply_text)

        # -----------------------------------------
        # CREATE GMAIL DRAFT REPLY
        # -----------------------------------------

        draft = create_reply_draft(
            service=service,
            original_email=email,
            reply_text=reply_text
        )

        print("\nDraft reply created")
        print(f"Draft ID: {draft['id']}")

        sleep(30)


# ---------------------------------------------------
# ENTRYPOINT
# ---------------------------------------------------

if __name__ == '__main__':
    main()
