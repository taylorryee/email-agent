from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import pickle
import os
import base64
import re

# SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]
def authenticate():
    creds = None

    if os.path.exists('token.pickle'):
        with open('token.pickle', 'rb') as token:
            creds = pickle.load(token)

    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(
            'credentials.json',
            SCOPES
        )

        creds = flow.run_local_server(port=0)

        with open('token.pickle', 'wb') as token:
            pickle.dump(creds, token)

    return creds


def get_latest_emails(service, n=1):
    """
    Fetches the n most recent emails from Gmail
    and returns parsed results with all fields
    necessary for threaded replies.
    """

    # ---------------------------------------------------
    # STEP 1:
    # Fetch recent message IDs
    # ---------------------------------------------------

    results = service.users().messages().list(
        userId='me',
        maxResults=n,
        q='in:inbox category:primary'
    ).execute()

    messages = results.get('messages', [])

    emails = []

    # ---------------------------------------------------
    # STEP 2:
    # Fetch full message data
    # ---------------------------------------------------

    for msg in messages:

        msg_data = service.users().messages().get(
            userId='me',
            id=msg['id'],
            format='full'
        ).execute()

        payload = msg_data.get('payload', {})

        headers = payload.get('headers', [])

        # ---------------------------------------------------
        # STEP 3:
        # Extract important headers
        # ---------------------------------------------------

        def get_header(name):
            return next(
                (
                    h['value']
                    for h in headers
                    if h['name'].lower() == name.lower()
                ),
                None
            )

        subject = get_header('Subject')
        sender = get_header('From')
        recipient = get_header('To')
        date = get_header('Date')

        # IMPORTANT FOR THREADING
        message_id = get_header('Message-ID')

        # Optional threading headers
        references = get_header('References')
        in_reply_to = get_header('In-Reply-To')

        # ---------------------------------------------------
        # STEP 4:
        # Extract plain text body
        # ---------------------------------------------------

        body = ""

        def extract_plain_text(parts):

            for part in parts:

                mime_type = part.get('mimeType')

                # Plain text section
                if mime_type == 'text/plain':

                    data = part['body'].get('data')

                    if data:
                        return base64.urlsafe_b64decode(
                            data
                        ).decode('utf-8', errors='ignore')

                # Nested multipart
                if 'parts' in part:
                    nested = extract_plain_text(part['parts'])

                    if nested:
                        return nested

            return ""

        # Multipart email
        if 'parts' in payload:
            body = extract_plain_text(payload['parts'])

        # Single-part email
        else:

            data = payload.get('body', {}).get('data')

            if data:
                body = base64.urlsafe_b64decode(
                    data
                ).decode('utf-8', errors='ignore')

        # ---------------------------------------------------
        # STEP 5:
        # Save parsed email
        # ---------------------------------------------------

        emails.append({

            # Gmail IDs
            "id": msg_data.get("id"),
            "thread_id": msg_data.get("threadId"),

            # Headers
            "from": sender,
            "to": recipient,
            "subject": subject,
            "date": date,

            # Threading metadata
            "message_id": message_id,
            "references": references,
            "in_reply_to": in_reply_to,

            # Content
            "body": body,

            # Optional debugging
            # "raw": msg_data
        })

    return emails

