from django.contrib import admin
from .models import Equipe, Tarefa, HistoricoMovimentacao, ConfiguracaoSistema
from .services import GoogleWorkspaceService, notificar_novo_espaco


@admin.register(Equipe)
class EquipeAdmin(admin.ModelAdmin):
    list_display = ('nome', 'aluno_1_nome', 'aluno_2_nome', 'drive_link')
    readonly_fields = ('drive_folder_id', 'drive_link', 'calendar_id')

    def save_model(self, request, obj, form, change):
        criou_espaco = False
        if not obj.drive_folder_id:
            try:
                gw = GoogleWorkspaceService()
                dados = gw.criar_espaco_equipe(obj.nome, obj.emails())
                obj.drive_folder_id = dados['folder_id']
                obj.drive_link = dados['folder_link']
                obj.calendar_id = dados['calendar_id']
                criou_espaco = True
            except Exception as e:
                self.message_user(request, f"Aviso: Erro ao integrar com Google ({e})", level='warning')
        super().save_model(request, obj, form, change)
        if criou_espaco:
            notificar_novo_espaco(obj)

    def delete_model(self, request, obj):
        if obj.drive_folder_id or obj.calendar_id:
            try:
                gw = GoogleWorkspaceService()
                gw.excluir_espaco_equipe(obj.drive_folder_id, obj.calendar_id)
            except Exception as e:
                self.message_user(
                    request,
                    f"Aviso: Equipe excluída, mas houve erro ao remover recursos no Google ({e})",
                    level='warning'
                )
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        gw = None
        for obj in queryset:
            if obj.drive_folder_id or obj.calendar_id:
                try:
                    if gw is None:
                        gw = GoogleWorkspaceService()
                    gw.excluir_espaco_equipe(obj.drive_folder_id, obj.calendar_id)
                except Exception as e:
                    self.message_user(
                        request,
                        f"Aviso: Erro ao remover recursos no Google da equipe '{obj.nome}' ({e})",
                        level='warning'
                    )
        super().delete_queryset(request, queryset)


@admin.register(Tarefa)
class TarefaAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'equipe', 'coluna', 'prazo')
    list_filter = ('equipe', 'coluna')


@admin.register(HistoricoMovimentacao)
class HistoricoMovimentacaoAdmin(admin.ModelAdmin):
    list_display = ('equipe', 'tarefa_titulo', 'coluna_anterior', 'coluna_nova', 'data_hora')
    list_filter = ('equipe',)
    readonly_fields = ('equipe', 'tarefa_titulo', 'coluna_anterior', 'coluna_nova', 'data_hora')

@admin.register(ConfiguracaoSistema)
class ConfiguracaoSistemaAdmin(admin.ModelAdmin):
    list_display = ('nome_instituicao', 'subtitulo', 'logo')

    def has_add_permission(self, request):
        return not ConfiguracaoSistema.objects.exists()