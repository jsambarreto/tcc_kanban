import json
from django.db.models import F
from django.utils import timezone
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.http import require_POST
from .models import Equipe, Tarefa, HistoricoMovimentacao
from .services import GoogleWorkspaceService, notificar_movimentacao
from django.conf import settings
from django.core.mail import send_mail


def lista_equipes(request):
    equipes = Equipe.objects.all()

    status_filtro = request.GET.get('status', 'todas')
    equipe_filtro = request.GET.get('equipe', '')

    tarefas_base = Tarefa.objects.select_related('equipe').all()
    if equipe_filtro.isdigit():
        tarefas_base = tarefas_base.filter(equipe_id=int(equipe_filtro))

    contadores = {
        'todas': tarefas_base.count(),
        'pendentes': tarefas_base.exclude(coluna='DONE').count(),
        'concluidas': tarefas_base.filter(coluna='DONE').count(),
    }

    tarefas = tarefas_base
    if status_filtro == 'pendentes':
        tarefas = tarefas.exclude(coluna='DONE')
    elif status_filtro == 'concluidas':
        tarefas = tarefas.filter(coluna='DONE')

    tarefas = tarefas.order_by(F('prazo').asc(nulls_last=True), 'equipe__nome', 'ordem')

    return render(request, 'kanban/lista_equipes.html', {
        'equipes': equipes,
        'tarefas': tarefas,
        'status_filtro': status_filtro,
        'equipe_filtro': equipe_filtro,
        'contadores': contadores,
        'hoje': timezone.localdate(),
    })


@staff_member_required
@require_POST
def excluir_equipe(request, equipe_id):
    equipe = get_object_or_404(Equipe, id=equipe_id)

    if equipe.drive_folder_id or equipe.calendar_id:
        try:
            gw = GoogleWorkspaceService()
            gw.excluir_espaco_equipe(equipe.drive_folder_id, equipe.calendar_id)
        except Exception:
            pass

    equipe.delete()
    return redirect('lista_equipes')


def quadro_kanban(request, equipe_id):
    equipe = get_object_or_404(Equipe, id=equipe_id)
    colunas = [
        {
            'codigo': codigo,
            'nome': nome,
            'tarefas': equipe.tarefas.filter(coluna=codigo)
        }
        for codigo, nome in Tarefa.COLUNAS
    ]
    historico = equipe.historico.all()[:20]
    return render(request, 'kanban/quadro.html', {
        'equipe': equipe,
        'colunas': colunas,
        'historico': historico,
    })


@staff_member_required
@require_POST
def criar_tarefa(request, equipe_id):
    equipe = get_object_or_404(Equipe, id=equipe_id)
    titulo = request.POST.get('titulo')
    descricao = request.POST.get('descricao', '')
    prazo = request.POST.get('prazo') or None

    tarefa = Tarefa.objects.create(
        equipe=equipe,
        titulo=titulo,
        descricao=descricao,
        prazo=prazo
    )

    if prazo and equipe.calendar_id:
        try:
            gw = GoogleWorkspaceService()
            event_id = gw.criar_evento_prazo(equipe.calendar_id, titulo, prazo, descricao)
            tarefa.calendar_event_id = event_id
            tarefa.save(update_fields=['calendar_event_id'])
        except Exception:
            pass

    try:
        destinatarios = list(dict.fromkeys(equipe.emails() + ['jorge.barreto@ifba.edu.br']))
        prazo_texto = tarefa.prazo.strftime('%d/%m/%Y') if hasattr(tarefa.prazo, 'strftime') else (prazo or 'Sem prazo definido')
        mensagem = (
            f"Uma nova atividade foi criada no quadro Kanban da equipe {equipe.nome}.\n\n"
            f"Atividade: {tarefa.titulo}\n"
            f"Prazo: {prazo_texto}\n"
            f"Descrição: {tarefa.descricao or 'Sem descrição'}\n\n"
            f"Acesse o quadro: https://kanban.jsambarreto.com.br"
        )
        send_mail(
            subject=f"[TCC Kanban - {equipe.nome}] Nova tarefa: {tarefa.titulo}",
            message=mensagem,
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=destinatarios,
            fail_silently=True,
        )
    except Exception:
        pass

    return redirect('quadro_kanban', equipe_id=equipe.id)


@staff_member_required
@require_POST
def editar_tarefa(request, tarefa_id):
    tarefa = get_object_or_404(Tarefa, id=tarefa_id)
    equipe = tarefa.equipe

    tarefa.titulo = request.POST.get('titulo', tarefa.titulo).strip()
    tarefa.descricao = request.POST.get('descricao', '').strip()
    novo_prazo = request.POST.get('prazo') or None
    tarefa.prazo = novo_prazo

    if equipe.calendar_id:
        try:
            gw = GoogleWorkspaceService()
            if novo_prazo and tarefa.calendar_event_id:
                gw.atualizar_evento_prazo(
                    equipe.calendar_id, tarefa.calendar_event_id,
                    tarefa.titulo, novo_prazo, tarefa.descricao
                )
            elif novo_prazo and not tarefa.calendar_event_id:
                tarefa.calendar_event_id = gw.criar_evento_prazo(
                    equipe.calendar_id, tarefa.titulo, novo_prazo, tarefa.descricao
                )
            elif not novo_prazo and tarefa.calendar_event_id:
                gw.excluir_evento_prazo(equipe.calendar_id, tarefa.calendar_event_id)
                tarefa.calendar_event_id = ''
        except Exception:
            pass

    tarefa.save()
    return redirect('quadro_kanban', equipe_id=equipe.id)


@staff_member_required
@require_POST
def excluir_tarefa(request, tarefa_id):
    tarefa = get_object_or_404(Tarefa, id=tarefa_id)
    equipe = tarefa.equipe

    if tarefa.calendar_event_id and equipe.calendar_id:
        try:
            gw = GoogleWorkspaceService()
            gw.excluir_evento_prazo(equipe.calendar_id, tarefa.calendar_event_id)
        except Exception:
            pass

    tarefa.delete()
    return redirect('quadro_kanban', equipe_id=equipe.id)


@staff_member_required
@require_POST
def mover_tarefa(request, tarefa_id):
    tarefa = get_object_or_404(Tarefa, id=tarefa_id)
    data = json.loads(request.body)
    nova_coluna = data.get('coluna')
    nova_ordem = data.get('ordem', 0)

    coluna_antiga_label = tarefa.get_coluna_display()
    mudou_coluna = tarefa.coluna != nova_coluna

    tarefa.coluna = nova_coluna
    tarefa.ordem = nova_ordem
    tarefa.save(update_fields=['coluna', 'ordem'])

    registro_json = None
    if mudou_coluna:
        coluna_nova_label = tarefa.get_coluna_display()
        registro = HistoricoMovimentacao.objects.create(
            equipe=tarefa.equipe,
            tarefa_titulo=tarefa.titulo,
            coluna_anterior=coluna_antiga_label,
            coluna_nova=coluna_nova_label,
        )
        notificar_movimentacao(tarefa, coluna_antiga_label, coluna_nova_label)
        registro_json = {
            'tarefa': registro.tarefa_titulo,
            'de': registro.coluna_anterior,
            'para': registro.coluna_nova,
            'data': registro.data_hora.strftime('%d/%m/%Y %H:%M'),
        }

    return JsonResponse({'status': 'ok', 'historico': registro_json})