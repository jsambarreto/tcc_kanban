from urllib.parse import quote
from django.db import models
from datetime import timedelta
from django.utils import timezone


class Equipe(models.Model):
    nome = models.CharField(max_length=100)
    aluno_1_nome = models.CharField(max_length=100)
    aluno_1_email = models.EmailField()
    aluno_2_nome = models.CharField(max_length=100)
    aluno_2_email = models.EmailField()

    # Preenchidos automaticamente via Google API
    drive_folder_id = models.CharField(max_length=255, blank=True)
    drive_link = models.URLField(blank=True)
    calendar_id = models.CharField(max_length=255, blank=True)

    def emails(self):
        return [self.aluno_1_email, self.aluno_2_email]

    @property
    def calendar_link(self):
        if not self.calendar_id:
            return ''
        return f"https://calendar.google.com/calendar/r?cid={quote(self.calendar_id)}"

    def __str__(self):
        return self.nome


class Tarefa(models.Model):
    COLUNAS = [
        ('TODO', 'A Fazer'),
        ('DOING', 'Em Andamento'),
        ('REVIEW', 'Em Revisão'),
        ('DONE', 'Concluído'),
    ]

    equipe = models.ForeignKey(Equipe, on_delete=models.CASCADE, related_name='tarefas')
    titulo = models.CharField(max_length=150)
    descricao = models.TextField(blank=True)
    coluna = models.CharField(max_length=10, choices=COLUNAS, default='TODO')
    ordem = models.PositiveIntegerField(default=0)
    prazo = models.DateField(null=True, blank=True)
    calendar_event_id = models.CharField(max_length=255, blank=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['ordem', 'id']

    @property
    def status_prazo(self):
        if self.coluna != 'TODO' or not self.prazo:
            return None

        hoje = timezone.localdate()
        if self.prazo < hoje:
            return 'vencido'
        if self.prazo <= hoje + timedelta(days=5):
            return 'proximo'
        return 'normal'

    def __str__(self):
        return f"[{self.equipe.nome}] {self.titulo}"


class HistoricoMovimentacao(models.Model):
    equipe = models.ForeignKey(Equipe, on_delete=models.CASCADE, related_name='historico')
    tarefa_titulo = models.CharField(max_length=150)
    coluna_anterior = models.CharField(max_length=50)
    coluna_nova = models.CharField(max_length=50)
    data_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data_hora']

    def __str__(self):
        return f"{self.tarefa_titulo}: {self.coluna_anterior} -> {self.coluna_nova}"

class ConfiguracaoSistema(models.Model):
    nome_instituicao = models.CharField(
        max_length=150,
        default='IFBA - Campus Euclides da Cunha',
        verbose_name='Nome da Instituição / Campus'
    )
    subtitulo = models.CharField(
        max_length=150,
        default='Gerenciamento de TCC',
        verbose_name='Título do Sistema'
    )
    logo = models.FileField(
        upload_to='logos/',
        blank=True,
        null=True,
        verbose_name='Logo / Símbolo (PNG, JPG ou SVG)'
    )

    class Meta:
        verbose_name = 'Configuração do Sistema'
        verbose_name_plural = 'Configurações do Sistema'

    def __str__(self):
        return self.nome_instituicao