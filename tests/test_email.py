import pytest
import resend
from resend.exceptions import ResendError

from suape.application.erros import FalhaNoEnvio
from suape.application.ports.evento_repository_port import Lote
from suape.domain.evento import Evento
from suape.infrastructure.email.conteudo import MontadorDeEmail
from suape.infrastructure.email.resend_notificador_adapter import ResendNotificadorAdapter
from suape.infrastructure.security.hmac_link_adapter import HmacLinkAdapter


def montar(*eventos: Evento):
    montador = MontadorDeEmail(
        suap_url="https://suap.teste", front_url="http://site.teste", url_login="http://api/login"
    )
    return montador.montar("Aluna", list(eventos), "http://api.teste/descadastro?token=x")


def material(url: str | None, descricao: str = "Slides") -> Evento:
    dados = {"id": "1", "disciplina": "Física", "descricao": descricao, "data": None, "url": url}
    return Evento("material", "material:1", dados)


def test_assunto_de_um_aviso_nao_mostra_a_nota():
    dados = {"disciplina": "Física", "etapa": "etapa_1", "antes": None, "nota": "35"}
    conteudo = montar(Evento("nota", "k", dados))
    assert conteudo.assunto == "Nota nova em Física"
    assert "Etapa 1: 35." in conteudo.texto


def test_dia_da_semana_sem_formato_conhecido_nao_aparece():
    dados = {"mudanca": "concedido", "refeicoes": {"cafe_da_manha": ["2", "3"], "ceia": []}}
    conteudo = montar(Evento("auxilio_alimentacao", "k", dados))
    assert "O auxílio foi concedido. Refeições: café da manhã, ceia." in conteudo.texto


def test_texto_do_suap_nao_vira_html():
    conteudo = montar(material(None, "<script>alert(1)</script>"))
    assert "<script>" not in conteudo.html


def test_so_links_http_sao_aceitos():
    assert "javascript:" not in montar(material("javascript:alert(1)")).html
    assert 'href="https://suap.teste/"' in montar(material("javascript:alert(1)")).html
    assert 'href="https://suap.teste/a.pdf"' in montar(material("/a.pdf")).html
    assert 'href="https://outro.teste/a.pdf"' in montar(material("https://outro.teste/a.pdf")).html


@pytest.mark.parametrize(
    ("mensagem", "causa"),
    [
        ("The exemplo.teste domain is not verified.", "EMAIL_REMETENTE"),
        ("You can only send testing emails to your own email address (a@b.co).", "conta do Resend"),
        ("Outro erro com a@b.co", "HTTP 403"),
    ],
)
async def test_recusa_do_resend_explica_a_causa_sem_mostrar_emails(monkeypatch, mensagem, causa):
    async def recusar(*_):
        raise ResendError(403, "validation_error", mensagem, "")

    monkeypatch.setattr(resend.Emails, "send_async", recusar)
    montador = MontadorDeEmail(
        suap_url="https://s.teste", front_url="http://f", url_login="http://l"
    )
    notificador = ResendNotificadorAdapter(
        api_key="x",
        remetente="a@b.co",
        montador=montador,
        links=HmacLinkAdapter("chave", "http://api.teste"),
    )
    with pytest.raises(FalhaNoEnvio, match=causa) as erro:
        await notificador.enviar(Lote("1", 1, "Aluna", "a@b.co", [material(None)]))
    assert "a@b.co" not in str(erro.value)
