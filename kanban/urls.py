from django.urls import path
from . import views

urlpatterns = [
    path('', views.lista_equipes, name='lista_equipes'),
    path('equipe/<int:equipe_id>/', views.quadro_kanban, name='quadro_kanban'),
    path('equipe/<int:equipe_id>/excluir/', views.excluir_equipe, name='excluir_equipe'),
    path('equipe/<int:equipe_id>/nova-tarefa/', views.criar_tarefa, name='criar_tarefa'),
    path('tarefa/<int:tarefa_id>/editar/', views.editar_tarefa, name='editar_tarefa'),
    path('tarefa/<int:tarefa_id>/excluir/', views.excluir_tarefa, name='excluir_tarefa'),
    path('api/tarefa/<int:tarefa_id>/mover/', views.mover_tarefa, name='mover_tarefa'),
]