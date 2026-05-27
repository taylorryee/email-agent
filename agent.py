from email_tools import get_latest_emails,authenticate
from googleapiclient.discovery import build
from dotenv import load_dotenv
import os
from openai import OpenAI
from time import sleep 

def main():
    creds = authenticate()
    service = build('gmail', 'v1', credentials=creds)

    # email = get_latest_emails(service, 1)
    
    load_dotenv()

    openai = OpenAI(
        api_key=os.getenv("OPENAI_API_KEY")
    )

    while True:
        email = get_latest_emails(service, 1)
        response = openai.responses.create(
            model = "gpt-4.1-mini",
            input = [{
                "role":"system",
                "content":f"""You are a email summarizing assistant. Summarize this email:{email[0]["body"]} """}]
            )

        print(response.output_text)
        sleep(30)
    


if __name__ == '__main__':
    main()

