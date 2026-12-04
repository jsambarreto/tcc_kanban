from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials

class GoogleWorkspaceService:
    def __init__(self, token_path='token.json'):
        # Escopos necessários: Drive e Calendar
        self.creds = Credentials.from_authorized_user_file(
            token_path,
            scopes=[
                'https://www.googleapis.com/auth/drive',
                'https://www.googleapis.com/auth/calendar'
            ]
        )
        self.drive = build('drive', 'v3', credentials=self.creds)
        self.calendar = build('calendar', 'v3', credentials=self.creds)

    def criar_espaco_equipe(self, nome_equipe: str, emails_alunos: list[str]):
        # 1. Criar pasta no Google Drive
        pasta_meta = {
            'name': f'TCC - {nome_equipe}',
            'mimeType': 'application/vnd.google-apps.folder'
        }
        pasta = self.drive.files().create(body=pasta_meta, fields='id, webViewLink').execute()
        folder_id = pasta['id']

        # Compartilhar pasta com a dupla
        for email in emails_alunos:
            self.drive.permissions().create(
                fileId=folder_id,
                body={'type': 'user', 'role': 'writer', 'emailAddress': email},
                sendNotificationEmail=True
            ).execute()

        # 2. Criar agenda secundária compartilhada
        agenda_meta = {
            'summary': f'TCC - {nome_equipe}',
            'timeZone': 'America/Bahia'
        }
        agenda = self.calendar.calendars().insert(body=agenda_meta).execute()
        calendar_id = agenda['id']

        # Compartilhar agenda com a dupla
        for email in emails_alunos:
            self.calendar.acl().insert(
                calendarId=calendar_id,
                body={
                    'scope': {'type': 'user', 'value': email},
                    'role': 'reader'  # Use 'writer' se quiser que eles também criem eventos
                }
            ).execute()

        return {
            'folder_id': folder_id,
            'folder_link': pasta['webViewLink'],
            'calendar_id': calendar_id
        }

    def criar_evento_prazo(self, calendar_id: str, titulo: str, data_iso: str, descricao: str = ''):
        """data_iso no formato 'YYYY-MM-DD' para evento de dia inteiro."""
        evento = {
            'summary': f'[TCC] {titulo}',
            'description': descricao,
            'start': {'date': data_iso},
            'end': {'date': data_iso},
        }
        return self.calendar.events().insert(calendarId=calendar_id, body=evento).execute()