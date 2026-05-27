from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import pickle
import os
import base64

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']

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
    Fetches the n most recent emails from Gmail and returns parsed results.
    """

    # Step 1: list recent message IDs, calling list gets lightweight metadata instead of full email object
    results = service.users().messages().list(
        userId='me', #current authenticated user
        maxResults=n #number of results to fetch
    ).execute() #execute runs your request and sends the HTTP request to google

    messages = results.get('messages', [])

    emails = []

    # Step 2: fetch full email for each ID
    for msg in messages: #Loop through the message ids we got and then download based on the ids we loop through
        msg_data = service.users().messages().get( #this is were you download the actual email
            userId='me',
            id=msg['id'],
            format='full'
        ).execute()

        # Step 3: extract headers
        headers = msg_data['payload'].get('headers', [])

        subject = next((h['value'] for h in headers if h['name'] == 'Subject'), None)
        sender = next((h['value'] for h in headers if h['name'] == 'From'), None)
        date = next((h['value'] for h in headers if h['name'] == 'Date'), None)

        body = ""

        payload = msg_data['payload']

        if 'parts' in payload:
            parts = payload['parts']

        for part in parts:
            if part['mimeType'] == 'text/plain':

                data = part['body'].get('data')

                if data:
                    body = base64.urlsafe_b64decode(data).decode('utf-8')
                    break

        emails.append({
            "id": msg['id'],
            "from": sender,
            "subject": subject,
            "date": date,
            "body":body
            # "raw": msg_data  # optional: keep full payload for debugging
        })

    return emails

def main():
    creds = authenticate()

    service = build('gmail', 'v1', credentials=creds) #This is the API connection. Gives you a authenticed Gmail object. 

    results = service.users().messages().list( #This uses the gmail object to and calls the list function. 
        userId='me',
        maxResults=10
    ).execute()

    messages = results.get('messages', [])

    print(messages)
    
    emails = get_latest_emails(service)

    print(emails)

if __name__ == '__main__':
    main()