from pathlib import Path
from django.core.mail import send_mail
from django.conf import settings
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = [
    'https://www.googleapis.com/auth/drive',
    'https://www.googleapis.com/auth/calendar',
]


class GoogleWorkspaceService:
    def __init__(self, token_path=None):
        if token_path:
            self.token_path = Path(token_path)
        else:
            caminho_data = Path(settings.BASE_DIR) / 'data' / 'token.json'
            caminho_raiz = Path(settings.BASE_DIR) / 'token.json'
            self.token_path = caminho_data if caminho_data.exists() else caminho_raiz

        self.creds = self._carregar_credenciais()
        self.drive = build('drive', 'v3', credentials=self.creds)
        self.calendar = build('calendar', 'v3', credentials=self.creds)

    def _carregar_credenciais(self):
        if not self.token_path.exists():
            raise FileNotFoundError(
                f"Arquivo '{self.token_path}' não encontrado. Execute 'python gerar_token.py' primeiro."
            )

        creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)

        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(self.token_path, 'w', encoding='utf-8') as token_file:
                token_file.write(creds.to_json())

        return creds

    def criar_espaco_equipe(self, nome_equipe: str, emails_alunos: list[str]):
        # 1. Pasta no Drive
        pasta = self.drive.files().create(
            body={'name': f'TCC - {nome_equipe}', 'mimeType': 'application/vnd.google-apps.folder'},
            fields='id, webViewLink'
        ).execute()

        for email in emails_alunos:
            self.drive.permissions().create(
                fileId=pasta['id'],
                body={'type': 'user', 'role': 'writer', 'emailAddress': email},
                sendNotificationEmail=True
            ).execute()

        # 2. Agenda compartilhada
        agenda = self.calendar.calendars().insert(
            body={'summary': f'TCC - {nome_equipe}', 'timeZone': 'America/Bahia'}
        ).execute()

        for email in emails_alunos:
            self.calendar.acl().insert(
                calendarId=agenda['id'],
                body={'scope': {'type': 'user', 'value': email}, 'role': 'reader'}
            ).execute()

        return {
            'folder_id': pasta['id'],
            'folder_link': pasta['webViewLink'],
            'calendar_id': agenda['id'],
        }

    def excluir_espaco_equipe(self, folder_id: str = '', calendar_id: str = ''):
        if folder_id:
            self.drive.files().update(
                fileId=folder_id,
                body={'trashed': True}
            ).execute()

        if calendar_id:
            self.calendar.calendars().delete(calendarId=calendar_id).execute()

    def criar_evento_prazo(self, calendar_id: str, titulo: str, data_iso: str, descricao: str = ''):
        evento = {
            'summary': f'[TCC] {titulo}',
            'description': descricao,
            'start': {'date': data_iso},
            'end': {'date': data_iso},
        }
        res = self.calendar.events().insert(calendarId=calendar_id, body=evento).execute()
        return res['id']

    def atualizar_evento_prazo(self, calendar_id: str, event_id: str, titulo: str, data_iso: str, descricao: str = ''):
        evento = {
            'summary': f'[TCC] {titulo}',
            'description': descricao,
            'start': {'date': data_iso},
            'end': {'date': data_iso},
        }
        self.calendar.events().update(
            calendarId=calendar_id,
            eventId=event_id,
            body=evento
        ).execute()

    def excluir_evento_prazo(self, calendar_id: str, event_id: str):
        self.calendar.events().delete(
            calendarId=calendar_id,
            eventId=event_id
        ).execute()


def notificar_equipe(equipe, assunto: str, mensagem: str):
    try:
        send_mail(
            subject=assunto,
            message=mensagem,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=equipe.emails(),
            fail_silently=False,
        )
    except Exception as e:
        print(f"[ERRO E-MAIL] Falha ao enviar notificação para {equipe.nome}: {e}")


def notificar_novo_espaco(equipe):
    assunto = f"[TCC - {equipe.nome}] Espaço de trabalho criado (Drive e Agenda)"
    mensagem = (
        f"Olá, equipe {equipe.nome}!\n\n"
        f"Seu espaço de trabalho do TCC foi criado:\n"
        f"- Pasta no Google Drive: {equipe.drive_link or 'Não configurada'}\n"
        f"- Google Agenda: {equipe.calendar_link or 'Não configurada'}\n"
    )
    notificar_equipe(equipe, assunto, mensagem)


def notificar_nova_tarefa(tarefa):
    assunto = f"[TCC - {tarefa.equipe.nome}] Nova tarefa: {tarefa.titulo}"
    mensagem = (
        f"Olá, equipe {tarefa.equipe.nome}!\n\n"
        f"O professor adicionou uma nova tarefa no quadro Kanban:\n"
        f"- Tarefa: {tarefa.titulo}\n"
        f"- Coluna: {tarefa.get_coluna_display()}\n"
    )
    if tarefa.descricao:
        mensagem += f"- Descrição: {tarefa.descricao}\n"
    if tarefa.prazo:
        mensagem += f"- Prazo (adicionado à Agenda): {tarefa.prazo.strftime('%d/%m/%Y')}\n"
    notificar_equipe(tarefa.equipe, assunto, mensagem)


def notificar_edicao_tarefa(tarefa):
    assunto = f"[TCC - {tarefa.equipe.nome}] Tarefa atualizada: {tarefa.titulo}"
    mensagem = (
        f"Olá, equipe {tarefa.equipe.nome}!\n\n"
        f"O professor editou uma tarefa no quadro Kanban:\n"
        f"- Tarefa: {tarefa.titulo}\n"
        f"- Coluna atual: {tarefa.get_coluna_display()}\n"
    )
    if tarefa.descricao:
        mensagem += f"- Descrição: {tarefa.descricao}\n"
    if tarefa.prazo:
        mensagem += f"- Prazo: {tarefa.prazo.strftime('%d/%m/%Y')}\n"
    notificar_equipe(tarefa.equipe, assunto, mensagem)


def notificar_exclusao_tarefa(equipe, titulo_tarefa: str):
    assunto = f"[TCC - {equipe.nome}] Tarefa removida: {titulo_tarefa}"
    mensagem = (
        f"Olá, equipe {equipe.nome}!\n\n"
        f"O professor removeu a tarefa '{titulo_tarefa}' do quadro Kanban (e o respectivo prazo da Agenda, se houver).\n"
    )
    notificar_equipe(equipe, assunto, mensagem)


def notificar_movimentacao(tarefa, coluna_antiga_label: str, coluna_nova_label: str):
    assunto = f"[TCC - {tarefa.equipe.nome}] Tarefa movida: {tarefa.titulo}"
    mensagem = (
        f"Olá, equipe {tarefa.equipe.nome}!\n\n"
        f"O professor atualizou o status de uma tarefa no quadro Kanban:\n"
        f"- Tarefa: {tarefa.titulo}\n"
        f"- Status anterior: {coluna_antiga_label}\n"
        f"- Novo status: {coluna_nova_label}\n"
    )
    if tarefa.prazo:
        mensagem += f"- Prazo: {tarefa.prazo.strftime('%d/%m/%Y')}\n"
    notificar_equipe(tarefa.equipe, assunto, mensagem)