import base64
import hashlib
import json
from contextlib import contextmanager
from itertools import count
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from suape.domain import termo
from suape.domain.tipo_aviso import TipoAviso
from suape.infrastructure.security.fernet_cifra_adapter import FernetCifraAdapter
from suape.presentation.api.main import criar_app

MEUS_DADOS = json.loads(
    (Path(__file__).parent / "fixtures/meus_dados.json").read_text(encoding="utf-8")
)
novos_ids = count(1000)


class SuapFalso:
    """Responde como o SUAP e confere o PKCE."""

    def __init__(self) -> None:
        self.dados = {**MEUS_DADOS, "id": next(novos_ids)}
        self.status_token = 200
        self.email_escolar = ""
        self.status_escolar = 200
        self.fora_do_ar = False
        self.desafio = ""
        self.logins = 0

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        if self.fora_do_ar:
            raise httpx.ConnectTimeout("tempo esgotado")
        if pedido.url.path == "/o/token/":
            form = {k: v[0] for k, v in parse_qs(pedido.content.decode()).items()}
            resumo = hashlib.sha256(form["code_verifier"].encode()).digest()
            assert base64.urlsafe_b64encode(resumo).rstrip(b"=").decode() == self.desafio
            assert form["code"] == "codigo-falso"
            assert form["client_secret"] == "segredo-falso"
            assert form["redirect_uri"] == "http://testserver/auth/callback"
            if self.status_token != 200:
                return httpx.Response(self.status_token, json={"error": "invalid_grant"})
            self.logins += 1
            return httpx.Response(
                200,
                json={
                    "access_token": f"acesso-{self.logins}",
                    "refresh_token": f"renovacao-{self.logins}",
                    "expires_in": 36000,
                },
            )
        assert pedido.headers["Authorization"] == f"Bearer acesso-{self.logins}"
        if pedido.url.path == "/api/ensino/meus-dados-aluno/":
            corpo = {"email_escolar": self.email_escolar, "cpf": MEUS_DADOS["cpf"]}
            return httpx.Response(self.status_escolar, json=corpo)
        assert pedido.url.path == "/api/rh/meus-dados/"
        return httpx.Response(200, json=self.dados)


@pytest.fixture
def suap() -> SuapFalso:
    return SuapFalso()


@contextmanager
def abrir(config, suap):
    app = criar_app(config, httpx.MockTransport(suap))
    with TestClient(app, follow_redirects=False) as cliente:
        yield cliente


@pytest.fixture
def cliente(config, suap):
    with abrir(config, suap) as cliente:
        yield cliente


def ir_ao_suap(cliente, suap, versao: str | None = termo.VERSAO) -> str:
    resposta = cliente.get("/auth/login", params={"termo": versao} if versao else {})
    assert resposta.status_code == 303
    url = urlparse(resposta.headers["location"])
    assert (url.netloc, url.path) == ("suap.teste", "/o/authorize/")
    parametros = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert parametros["code_challenge_method"] == "S256"
    suap.desafio = parametros["code_challenge"]
    return parametros["state"]


def entrar(cliente, suap, versao: str | None = termo.VERSAO) -> httpx.Response:
    estado = ir_ao_suap(cliente, suap, versao)
    return cliente.get("/auth/callback", params={"code": "codigo-falso", "state": estado})


async def consultar(url: str, sql: str, **parametros) -> list:
    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.begin() as conexao:
        resultado = await conexao.execute(text(sql), parametros)
        return list(resultado.mappings()) if resultado.returns_rows else []


def test_primeiro_login_cria_o_cadastro(cliente, suap):
    resposta = entrar(cliente, suap)
    assert resposta.headers["location"] == "http://site.teste/?novo=1"
    sessao = next(c for c in resposta.headers.get_list("set-cookie") if "suape_sessao" in c)
    assert "HttpOnly" in sessao
    assert "samesite=lax" in sessao.lower()

    eu = cliente.get("/me")
    assert eu.headers["cache-control"] == "no-store"
    corpo = eu.json()
    preferencias = corpo.pop("preferencias")
    assert corpo == {
        "nome": "Aluna Teste",
        "email_aviso": "aluna@example.com",
        "status": "ativo",
        "hora_resumo": "07:00:00",
        "email_pendente": None,
        "termo_pendente": False,
    }
    assert {p["tipo"] for p in preferencias} == set(TipoAviso)
    assert len(preferencias) == 16
    assert all(p["ativo"] for p in preferencias)


async def test_banco_guarda_tokens_cifrados_e_nenhum_dado_a_mais(config, cliente, suap):
    entrar(cliente, suap)
    url = config.database_url.get_secret_value()
    (linha,) = await consultar(
        url,
        "SELECT * FROM alunos JOIN tokens ON aluno_id = id WHERE suap_user_id = :id",
        id=str(suap.dados["id"]),
    )
    conteudo = str(dict(linha))
    for proibido in ("acesso-1", "renovacao-1", MEUS_DADOS["cpf"], MEUS_DADOS["rg"]):
        assert proibido not in conteudo
    cifra = FernetCifraAdapter(config.chaves_cifra.get_secret_value())
    assert cifra.decifrar(linha["access_token_cifrado"]) == "acesso-1"
    assert cifra.decifrar(linha["refresh_token_cifrado"]) == "renovacao-1"


async def test_segundo_login_mantem_as_escolhas_e_troca_os_tokens(config, cliente, suap):
    entrar(cliente, suap)
    cliente.patch("/me", json={"hora_resumo": "06:30", "preferencias": {"nota": False}})
    antes = cliente.get("/me").json()
    suap.dados["nome_usual"] = "Nome Novo"
    entrar(cliente, suap)
    assert cliente.get("/me").json() == {**antes, "nome": "Nome Novo"}

    linhas = await consultar(
        config.database_url.get_secret_value(),
        "SELECT refresh_token_cifrado FROM alunos JOIN tokens ON aluno_id = id"
        " WHERE suap_user_id = :id",
        id=str(suap.dados["id"]),
    )
    cifra = FernetCifraAdapter(config.chaves_cifra.get_secret_value())
    assert [cifra.decifrar(x["refresh_token_cifrado"]) for x in linhas] == ["renovacao-2"]


def test_so_a_conta_recem_criada_volta_como_nova(cliente, suap):
    assert entrar(cliente, suap).headers["location"] == "http://site.teste/?novo=1"
    assert entrar(cliente, suap).headers["location"] == "http://site.teste/"

    # Quem apagou a conta e se cadastrou outra vez passa pelos primeiros passos de novo
    assert cliente.delete("/me").status_code == 204
    assert entrar(cliente, suap).headers["location"] == "http://site.teste/?novo=1"


async def test_login_reativa_acesso_vencido_mas_nao_desfaz_pausa(config, cliente, suap):
    entrar(cliente, suap)
    await consultar(
        config.database_url.get_secret_value(),
        "UPDATE alunos SET status = 'precisa_login' WHERE suap_user_id = :id",
        id=str(suap.dados["id"]),
    )
    assert cliente.patch("/me", json={"pausado": False}).status_code == 409
    entrar(cliente, suap)
    assert cliente.get("/me").json()["status"] == "ativo"

    assert cliente.patch("/me", json={"pausado": True}).json()["status"] == "pausado"
    entrar(cliente, suap)
    assert cliente.get("/me").json()["status"] == "pausado"
    assert cliente.patch("/me", json={"pausado": False}).json()["status"] == "ativo"


def test_altera_so_o_que_foi_enviado(cliente, suap):
    entrar(cliente, suap)
    antes = cliente.get("/me").json()
    depois = cliente.patch(
        "/me", json={"hora_resumo": "06:30", "preferencias": {"material": False}}
    ).json()
    assert depois["hora_resumo"] == "06:30:00"
    assert [p["tipo"] for p in depois["preferencias"] if not p["ativo"]] == ["material"]
    assert depois["email_aviso"] == antes["email_aviso"]
    assert cliente.get("/me").json() == depois


@pytest.mark.parametrize(
    "corpo",
    [
        # Trocar o e-mail exige confirmação: POST /me/email
        {"email_aviso": "outro@example.com"},
        {"preferencias": {"inexistente": True}},
        {"nome": "x"},
        {"hora_resumo": "07:00Z"},
    ],
)
def test_recusa_alteracao_invalida(cliente, suap, corpo):
    entrar(cliente, suap)
    assert cliente.patch("/me", json=corpo).status_code == 422


def test_usa_o_email_escolar_e_volta_ao_academico_sem_ele(config):
    for escolar, status, esperado in (
        ("aluna@escolar.example.com", 200, "aluna@escolar.example.com"),
        ("", 200, "aluna@example.com"),
        ("aluna@escolar.example.com", 403, "aluna@example.com"),
        ("aluna@escolar.example.com", 502, "aluna@example.com"),
    ):
        suap = SuapFalso()
        suap.email_escolar, suap.status_escolar = escolar, status
        with abrir(config, suap) as cliente:
            entrar(cliente, suap)
            assert cliente.get("/me").json()["email_aviso"] == esperado


def test_state_errado_ou_ausente_nao_entra(cliente, suap):
    ir_ao_suap(cliente, suap)
    for params in ({"code": "codigo-falso", "state": "é-outro"}, {"code": "codigo-falso"}):
        resposta = cliente.get("/auth/callback", params=params)
        assert resposta.headers["location"] == "http://site.teste/?erro=login_expirado"
    assert suap.logins == 0
    assert cliente.get("/me").status_code == 401


def test_callback_nao_pode_ser_repetido(cliente, suap):
    estado = ir_ao_suap(cliente, suap)
    params = {"code": "codigo-falso", "state": estado}
    cliente.get("/auth/callback", params=params)
    resposta = cliente.get("/auth/callback", params=params)
    assert resposta.headers["location"].endswith("?erro=login_expirado")
    assert suap.logins == 1


def test_falhas_do_suap_voltam_ao_site_com_o_motivo(cliente, suap):
    estado = ir_ao_suap(cliente, suap)
    resposta = cliente.get("/auth/callback", params={"error": "access_denied", "state": estado})
    assert resposta.headers["location"].endswith("?erro=login_cancelado")

    suap.status_token = 400
    assert entrar(cliente, suap).headers["location"].endswith("?erro=login_recusado")
    suap.status_token = 502
    assert entrar(cliente, suap).headers["location"].endswith("?erro=suap_indisponivel")

    estado = ir_ao_suap(cliente, suap)
    suap.fora_do_ar = True
    resposta = cliente.get("/auth/callback", params={"code": "codigo-falso", "state": estado})
    assert resposta.headers["location"].endswith("?erro=suap_indisponivel")
    assert cliente.get("/me").status_code == 401


def test_sessao_exige_cookie_valido_e_logout_encerra(cliente, suap):
    assert cliente.get("/me").status_code == 401
    assert cliente.patch("/me", json={"pausado": True}).status_code == 401

    # O cookie do login em andamento não vale como sessão
    ir_ao_suap(cliente, suap)
    em_andamento = cliente.cookies["suape_login"]
    assert cliente.get("/me", headers={"Cookie": f"suape_sessao={em_andamento}"}).status_code == 401

    entrar(cliente, suap)
    assert cliente.get("/me").status_code == 200
    assert cliente.post("/auth/logout").status_code == 204
    assert cliente.get("/me").status_code == 401


def test_cors_so_libera_o_site(cliente):
    for origem, liberada in (("http://site.teste", True), ("http://outro.teste", False)):
        resposta = cliente.get("/health", headers={"Origin": origem})
        assert (resposta.headers.get("access-control-allow-origin") == origem) is liberada


def test_cookie_e_secure_com_https(config, suap):
    https = config.model_copy(update={"suap_redirect_uri": "https://api.teste/auth/callback"})
    with abrir(https, suap) as cliente:
        assert "Secure" in cliente.get("/auth/login").headers["set-cookie"]


def test_sem_app_oauth_configurado_devolve_503(config, suap):
    with abrir(config.model_copy(update={"suap_client_id": None}), suap) as cliente:
        assert cliente.get("/auth/login").status_code == 503
        assert cliente.get("/health").status_code == 200
