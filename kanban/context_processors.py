from .models import ConfiguracaoSistema


def configuracao_sistema(request):
    config = ConfiguracaoSistema.objects.first()
    if not config:
        config = ConfiguracaoSistema(
            nome_instituicao='IFBA - Campus Euclides da Cunha',
            subtitulo='Gerenciamento de TCC',
        )
    return {'config_sistema': config}