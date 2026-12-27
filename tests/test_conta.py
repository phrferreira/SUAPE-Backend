"""Termo, troca de e-mail confirmada por link e descadastro."""

import logging
import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

import pytest
import resend
from cryptography.fernet import Fernet
from resend.exceptions import ResendError
from test_login import SuapFalso, abrir, consultar, entrar

from suape.application.erros import LinkInvalido
from suape.domain import termo
from suape.infrastructure.security.hmac_link_adapter import HmacLinkAdapter
from suape.presentation.api.logs import esconder_parametros
from suape.presentation.montagem import criar_links

AGORA = datetime(2026, 12, 27, 12, tzinfo=UTC)
NOVO = "digitado@example.com"


@pytest.fixture
def suap() -> SuapFalso:
    return SuapFalso()


@pytest.fixture
def emails(monkeypatch) -> list:
    enviados = []

    async def enviar(mensagem, _):
        enviados.append(mensagem)
        return {"id": "falso"}

    monkeypatch.setattr(resend.Emails, "send_async", enviar)
    return enviados


@pytest.fixture
def cliente(config, suap, emails):
    config = config.model_copy(
        update={"resend_api_key": config.suap_client_secret, "email_remetente": "a@example.com"}
    )
    with abrir(config, suap) as cliente:
        yield cliente


def caminho(url: str) -> str:
    partes = urlsplit(url)
    return f"{partes.path}?{partes.query}"


def link_do(email: dict) -> str:
    return caminho(re.search(r"http://testserver/\S+", email["text"])[0])


async def buscar_aluno(config, suap) -> list:
    return await consultar(
        config.database_url.get_secret_value(),
        "SELECT * FROM alunos WHERE suap_user_id = :id",
        id=str(suap.dados["id"]),
    )


async def liberar_novo_pedido(config, suap) -> None:
    await consultar(
        config.database_url.get_secret_value(),
        "UPDATE alunos SET email_pedido_em = now() - interval '1 hour' WHERE suap_user_id = :id",
        id=str(suap.dados["id"]),
    )


# Termo


def test_termo_e_publico(cliente):
    corpo = cliente.get("/termo").json()
    assert corpo["versao"] == termo.VERSAO
    assert "não é um sistema oficial do IFRN" in corpo["texto"]


@pytest.mark.parametrize("versao", [None, "2020-01-01", "x" * 10_000])
async def test_sem_aceitar_o_termo_atual_nada_e_guardado(config, cliente, suap, versao):
    resposta = entrar(cliente, suap, versao)
    assert resposta.headers["location"] == "http://site.teste/?erro=termo_pendente"
    assert cliente.get("/me").status_code == 401
    assert await buscar_aluno(config, suap) == []


async def test_aceite_vale_para_os_proximos_logins_ate_o_termo_mudar(config, cliente, suap):
    entrar(cliente, suap)
    (antes,) = await buscar_aluno(config, suap)
    assert antes["termo_versao"] == termo.VERSAO
    assert entrar(cliente, suap, None).headers["location"] == "http://site.teste/"
    entrar(cliente, suap)
    (depois,) = await buscar_aluno(config, suap)
    assert depois["termo_aceito_em"] == antes["termo_aceito_em"]

    await consultar(
        config.database_url.get_secret_value(),
        "UPDATE alunos SET termo_versao = 'velha' WHERE id = :id",
        id=antes["id"],
    )
    assert cliente.get("/me").json()["termo_pendente"] is True
    assert entrar(cliente, suap, None).headers["location"].endswith("?erro=termo_pendente")
    entrar(cliente, suap)
    assert cliente.get("/me").json()["termo_pendente"] is False
    (novo,) = await buscar_aluno(config, suap)
    assert novo["termo_aceito_em"] > antes["termo_aceito_em"]


# Troca de e-mail


def test_email_novo_so_vale_depois_da_confirmacao(cliente, suap, emails):
    entrar(cliente, suap)
    pedido = cliente.post("/me/email", json={"email": NOVO})
    assert pedido.status_code == 202
    assert pedido.json()["email_aviso"] == "aluna@example.com"
    assert pedido.json()["email_pendente"] == NOVO

    (email,) = emails
    assert email["to"] == [NOVO]
    # Quem recebe pode não ser o aluno
    assert "Aluna Teste" not in email["text"] + email["html"]
    link = link_do(email)
    assert NOVO not in link

    # O link abre sem login, e só abrir não confirma
    cliente.cookies.clear()
    pagina = cliente.get(link)
    assert pagina.status_code == 200
    assert '<form method="post"' in pagina.text
    assert pagina.headers["referrer-policy"] == "no-referrer"
    entrar(cliente, suap)
    assert cliente.get("/me").json()["email_aviso"] == "aluna@example.com"

    assert cliente.post(link).status_code == 200
    eu = cliente.get("/me").json()
    assert (eu["email_aviso"], eu["email_pendente"]) == (NOVO, None)
    assert cliente.post(link).status_code == 400


def test_aluno_sem_email_no_suap_pode_informar_um(cliente, suap, emails):
    suap.dados["email"] = ""
    entrar(cliente, suap)
    assert cliente.get("/me").json()["email_aviso"] is None
    cliente.post("/me/email", json={"email": NOVO})
    cliente.post(link_do(emails[0]))
    assert cliente.get("/me").json()["email_aviso"] == NOVO


async def test_pedido_novo_espera_e_cancela_o_link_anterior(config, cliente, suap, emails):
    entrar(cliente, suap)
    cliente.post("/me/email", json={"email": NOVO})
    assert cliente.post("/me/email", json={"email": "b@example.com"}).status_code == 429
    assert len(emails) == 1

    await liberar_novo_pedido(config, suap)
    assert cliente.post("/me/email", json={"email": "b@example.com"}).status_code == 202
    assert cliente.post(link_do(emails[0])).status_code == 400
    assert cliente.post(link_do(emails[1])).status_code == 200
    assert cliente.get("/me").json()["email_aviso"] == "b@example.com"


def test_falha_no_envio_deixa_tentar_de_novo(cliente, suap, monkeypatch):
    entrar(cliente, suap)

    async def recusar(*_):
        raise ResendError(403, "validation_error", f"recusado {NOVO}", "")

    with monkeypatch.context() as troca:
        troca.setattr(resend.Emails, "send_async", recusar)
        resposta = cliente.post("/me/email", json={"email": NOVO})
    assert resposta.status_code == 502
    assert cliente.get("/me").json()["email_pendente"] is None
    assert cliente.post("/me/email", json={"email": NOVO}).status_code == 202


def test_troca_de_email_recusada(config, cliente, suap):
    assert cliente.post("/me/email", json={"email": NOVO}).status_code == 401
    entrar(cliente, suap)
    assert cliente.post("/me/email", json={"email": "sem-arroba"}).status_code == 422
    with abrir(config, suap) as sem_resend:
        entrar(sem_resend, suap)
        assert sem_resend.post("/me/email", json={"email": NOVO}).status_code == 503


# Descadastro


async def test_apagar_a_conta_pelo_site(config, cliente, suap):
    entrar(cliente, suap)
    copia = cliente.cookies["suape_sessao"]
    assert cliente.delete("/me").status_code == 204
    assert await buscar_aluno(config, suap) == []
    assert cliente.get("/me").status_code == 401
    # Uma cópia do cookie também não serve mais
    velho = {"Cookie": f"suape_sessao={copia}"}
    assert cliente.get("/me", headers=velho).status_code == 401
    assert cliente.post("/me/email", json={"email": NOVO}, headers=velho).status_code == 401
    assert cliente.patch("/me", json={"pausado": True}, headers=velho).status_code == 401


async def test_descadastro_pelo_link_apaga_so_o_dono(config, cliente, suap):
    entrar(cliente, suap)
    (aluno,) = await buscar_aluno(config, suap)
    outro = SuapFalso()
    with abrir(config, outro) as outra_pessoa:
        entrar(outra_pessoa, outro)

    link = caminho(criar_links(config).descadastro(aluno["id"]))
    cliente.cookies.clear()
    assert "Apagar conta e dados" in cliente.get(link).text
    assert len(await buscar_aluno(config, suap)) == 1  # só abrir não apaga

    # O corpo é o que o Gmail manda no cancelamento em um clique
    resposta = cliente.post(link, data={"List-Unsubscribe": "One-Click"})
    assert resposta.status_code == 200
    assert await buscar_aluno(config, suap) == []
    assert len(await buscar_aluno(config, outro)) == 1
    tokens = await consultar(
        config.database_url.get_secret_value(),
        "SELECT 1 FROM tokens WHERE aluno_id = :id",
        id=aluno["id"],
    )
    assert tokens == []
    assert cliente.post(link).status_code == 200  # repetir não é erro


def test_link_adulterado_nao_abre(config, cliente):
    link = caminho(criar_links(config).descadastro(1))
    for ruim in (link[:-1] + ("A" if link[-1] != "A" else "E"), "/descadastro", link + ".é"):
        assert cliente.get(ruim).status_code == 400
        assert cliente.post(ruim).status_code == 400


# Links e log


def token(url: str) -> str:
    return url.split("token=")[1]


def test_link_de_descadastro_nao_muda_entre_envios():
    links = HmacLinkAdapter("chave", "http://api.teste/")
    assert links.descadastro(7) == links.descadastro(7)
    assert links.ler_descadastro(token(links.descadastro(7))) == 7


def test_link_vale_so_para_o_seu_uso_e_ate_vencer():
    links = HmacLinkAdapter("chave", "http://api.teste")
    confirmacao = token(links.confirmacao(7, NOVO, AGORA + timedelta(hours=24)))
    assert links.ler_confirmacao(confirmacao, AGORA) == 7
    assert links.confirma(confirmacao, NOVO)
    assert not links.confirma(confirmacao, "outro@example.com")
    with pytest.raises(LinkInvalido):
        links.ler_confirmacao(confirmacao, AGORA + timedelta(hours=24))
    with pytest.raises(LinkInvalido):
        links.ler_descadastro(confirmacao)
    with pytest.raises(LinkInvalido):
        links.ler_confirmacao(token(links.descadastro(7)), AGORA)


def test_link_sobrevive_a_troca_da_chave():
    antiga, nova = Fernet.generate_key().decode(), Fernet.generate_key().decode()
    velho = token(HmacLinkAdapter(antiga, "http://api").descadastro(7))
    assert HmacLinkAdapter(f"{nova},{antiga}", "http://api").ler_descadastro(velho) == 7
    with pytest.raises(LinkInvalido):
        HmacLinkAdapter(nova, "http://api").ler_descadastro(velho)


def test_log_de_acesso_nao_mostra_parametros():
    args = ("127.0.0.1:1", "GET", "/auth/callback?code=segredo&state=x", "1.1", 303)
    registro = logging.LogRecord("uvicorn.access", 20, "", 0, '%s - "%s %s HTTP/%s" %d', args, None)
    assert esconder_parametros(registro)
    assert registro.getMessage() == '127.0.0.1:1 - "GET /auth/callback HTTP/1.1" 303'
