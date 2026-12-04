import os
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/calendar',
]

def gerar_token():
    creds = None

    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists('credentials.json'):
                raise FileNotFoundError(
                    "Arquivo 'credentials.json' não encontrado na raiz do projeto."
                )
            flow = InstalledAppFlow.from_client_secrets_file('credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)

        with open('token.json', 'w', encoding='utf-8') as token_file:
            token_file.write(creds.to_json())
        print("Sucesso! Arquivo 'token.json' gerado na raiz do projeto.")
    else:
        print("O arquivo 'token.json' já existe e está válido.")

if __name__ == '__main__':
    gerar_token()