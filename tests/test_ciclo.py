"""O ciclo inteiro, com banco de verdade e respostas falsas do SUAP e do Resend."""

import asyncio
import json
from collections import Counter
from contextlib import asynccontextmanager
from datetime import UTC, datetime, time, timedelta
from itertools import count
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
import resend
from fastapi.testclient import TestClient
from resend.exceptions import ResendError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from suape.application.ports.suap_auth_port import DadosSuap, TokensSuap
from suape.domain import termo
from suape.domain.datas import FUSO
from suape.domain.evento import Evento
from suape.domain.fonte import Fonte
from suape.domain.snapshot import Snapshot
from suape.domain.tipo_aviso import TipoAviso
from suape.infrastructure.database.aluno_repository_adapter import AlunoRepositoryAdapter
from suape.infrastructure.database.sessao import criar_engine, criar_fabrica_sessao
from suape.infrastructure.database.snapshot_repository_adapter import SnapshotRepositoryAdapter
from suape.infrastructure.security.fernet_cifra_adapter import FernetCifraAdapter
from suape.infrastructure.suap.suap_consulta_adapter import SuapConsultaAdapter
from suape.presentation.api.main import criar_app
from suape.presentation.worker.__main__ import montar_worker

novos_ids = count(9000)
VAZIO = {"results": [], "count": 0, "next": None, "previous": None}


def ler(nome: str) -> dict:
    caminho = Path(__file__).parent / f"fixtures/{nome}.json"
    return json.loads(caminho.read_text(encoding="utf-8"))


class SuapFalso:
    def __init__(self) -> None:
        self.chamadas: Counter[str] = Counter()
        self.status: dict[str, int] = {}
        self.renovacoes = 0
        self.erro_renovacao: tuple[int, str] | None = None
        self.token_valido = "acesso-0"
        self.rotas = {
            "/api/ensino/meus-periodos-letivos/": ler("periodos"),
            "/api/ensino/diarios/2027.1/": VAZIO,
            "/api/ensino/diarios/2026.1/": ler("diarios"),
            "/api/ensino/frequencia-periodo-letivo/2026/1/": ler("frequencia"),
            "/api/ensino/meu-calendario-academico/2026/1/": ler("calendario"),
        }
        self.publicar("antes")

    def publicar(self, momento: str) -> None:
        self.rotas |= {
            "/api/ensino/meu-boletim/2026/1/": ler(f"boletim_{momento}"),
            "/api/ensino/diarios/501/trabalhos/": ler(f"trabalhos_{momento}"),
            "/api/ensino/diarios/501/materiais/": ler(f"materiais_{momento}"),
            "/api/ensino/diarios/501/topicos/": ler(f"topicos_{momento}"),
            "/api/ensino/minhas-proximas-avaliacoes/": ler(f"avaliacoes_{momento}"),
            "/api/ensino/mensagens/entrada/nao-lidas/": ler(f"mensagens_{momento}"),
            "/api/v2/restaurante/frequencia/": ler(f"restaurante_{momento}"),
            "/api/ae/falta-alimentacao/": ler(f"justificativas_{momento}"),
            "/api/ae/auxilio-alimentacao/": ler(f"auxilio_{momento}"),
        }

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        caminho = pedido.url.path
        self.chamadas[caminho] += 1
        if caminho == "/o/token/":
            form = {k: v[0] for k, v in parse_qs(pedido.content.decode()).items()}
            assert form["grant_type"] == "refresh_token"
            assert form["refresh_token"] == f"renovacao-{self.renovacoes}"
            if self.erro_renovacao:
                status, erro = self.erro_renovacao
                return httpx.Response(status, json={"error": erro})
            self.renovacoes += 1
            self.token_valido = f"acesso-{self.renovacoes}"
            novos = {
                "access_token": self.token_valido,
                "refresh_token": f"renovacao-{self.renovacoes}",
                "expires_in": 36000,
            }
            return httpx.Response(200, json=novos)
        assert pedido.method == "GET"
        if pedido.headers["Authorization"] != f"Bearer {self.token_valido}":
            return httpx.Response(401)
        for trecho, status in self.status.items():
            if trecho in caminho:
                return httpx.Response(status)
        return httpx.Response(200, json=self.rotas[caminho])


class Cenario:
    def __init__(self, config, suap) -> None:
        self.suap = suap
        self.agora = datetime.now(UTC)
        self.url = config.database_url.get_secret_value()
        self.ciclo = self.resumo = None
        self.aluno_id = 0

    async def rodar(self, depois_de: timedelta = timedelta(0)) -> None:
        self.agora += depois_de
        await self.ciclo.executar()

    async def sql(self, comando: str, **parametros) -> list:
        engine = create_async_engine(self.url, poolclass=NullPool)
        async with engine.begin() as conexao:
            resultado = await conexao.execute(text(comando), parametros)
            return list(resultado.mappings()) if resultado.returns_rows else []


MEIA_HORA = timedelta(minutes=30)


@pytest.fixture
def emails(monkeypatch) -> list:
    enviados = []

    async def enviar(mensagem, opcoes):
        enviados.append({**mensagem, **opcoes})
        return {"id": "falso"}

    monkeypatch.setattr(resend.Emails, "send_async", enviar)
    return enviados


@asynccontextmanager
async def preparar(config, validade=timedelta(days=30)):
    config = config.model_copy(
        update={
            "suap_pausa_segundos": 0,
            "resend_api_key": config.suap_client_secret,
            "email_remetente": "SUAPE <avisos@example.com>",
        }
    )
    cenario = Cenario(config, SuapFalso())
    await cenario.sql("TRUNCATE alunos, ciclos CASCADE")
    engine = criar_engine(cenario.url)
    alunos = AlunoRepositoryAdapter(
        criar_fabrica_sessao(engine), FernetCifraAdapter(config.chaves_cifra.get_secret_value())
    )
    salvo = await alunos.salvar_login(
        DadosSuap(str(next(novos_ids)), "Aluna Teste", "aluna@example.com"),
        TokensSuap("acesso-0", "renovacao-0", cenario.agora + validade),
        termo.VERSAO,
        cenario.agora,
    )
    cenario.aluno_id = salvo.aluno_id
    cenario.alunos = alunos
    transporte = httpx.MockTransport(cenario.suap)
    async with montar_worker(config, transporte, lambda: cenario.agora) as worker:
        cenario.ciclo, cenario.resumo = worker
        yield cenario
    await engine.dispose()


@pytest.fixture
async def cenario(config, emails):
    async with preparar(config) as cenario:
        yield cenario


async def test_primeira_foto_em_silencio_e_depois_um_email_so(cenario, emails):
    await cenario.rodar()
    assert emails == []

    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    (email,) = emails
    assert email["to"] == ["aluna@example.com"]
    assert email["subject"] == "9 novidades no SUAP"
    for trecho in (
        "Nota nova em Matemática",
        "Etapa 2: 85.",
        "Etapa 1: 75 (antes era 70).",
        "Agora: Aprovado (antes era Matriculado).",
        "Total de faltas: 4 (antes eram 2). Frequência: 90,5%.",
        "Seminário. Prazo: 20/05/2026",
        "https://suap.teste/edu/trabalho/2/",
        "https://exemplo.teste/2.pdf",
        "Aula remarcada. De: Professora Teste",
        "não é um sistema oficial do IFRN",
    ):
        assert trecho in email["text"]
        assert trecho in email["html"]

    await cenario.rodar(MEIA_HORA)
    assert len(emails) == 1
    (linha,) = await cenario.sql("SELECT count(*) AS n FROM eventos WHERE enviado_em IS NOT NULL")
    assert linha["n"] == 9


async def test_sem_aceite_do_termo_nada_e_consultado(cenario, emails):
    await cenario.sql("UPDATE alunos SET termo_versao = NULL, termo_aceito_em = NULL")
    await cenario.rodar()
    assert not cenario.suap.chamadas
    assert await cenario.alunos.listar_para_resumo(cenario.agora.replace(hour=23)) == []


async def test_email_leva_o_link_de_descadastro(cenario, emails):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    link = emails[0]["headers"]["List-Unsubscribe"].strip("<>")
    assert link.startswith("http://testserver/descadastro?token=")
    assert emails[0]["headers"]["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert link in emails[0]["text"]
    assert link in emails[0]["html"]


async def test_conta_apagada_nao_deixa_dados_nem_recebe_avisos(cenario, emails):
    await cenario.rodar()
    await cenario.alunos.apagar(cenario.aluno_id)
    for tabela in ("tokens", "preferencias", "snapshots", "eventos"):
        assert await cenario.sql(f"SELECT 1 FROM {tabela}") == []
    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    assert emails == []


async def test_cada_fonte_respeita_o_seu_intervalo(cenario):
    await cenario.rodar()
    chamadas = cenario.suap.chamadas
    await cenario.rodar(timedelta(minutes=10))
    assert chamadas["/api/ensino/meu-boletim/2026/1/"] == 1
    # O ciclo seguinte pode começar um pouco antes de 30 minutos exatos
    await cenario.rodar(timedelta(minutes=19, seconds=59))
    assert chamadas["/api/ensino/meu-boletim/2026/1/"] == 2
    assert chamadas["/api/ensino/diarios/501/trabalhos/"] == 2
    assert chamadas["/api/ensino/diarios/2026.1/"] == 1
    await cenario.rodar(timedelta(days=1))
    assert chamadas["/api/ensino/diarios/2026.1/"] == 2


async def test_restaurante_a_cada_ciclo_e_o_resto_a_cada_3_horas(cenario, emails):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    for trecho in (
        "Almoço de 06/05/2026. Faltas restantes antes do bloqueio: 1.",
        "Motivo: Limite de faltas. Previsão de desbloqueio: 14/05/2026.",
    ):
        assert trecho in emails[0]["text"]
    for titulo in ("Justificativa", "Tópico novo", "Avaliação marcada"):
        assert titulo not in emails[0]["text"]
    assert cenario.suap.chamadas["/api/ensino/diarios/501/topicos/"] == 1
    assert cenario.suap.chamadas["/api/ae/auxilio-alimentacao/"] == 1

    await cenario.rodar(timedelta(hours=2, minutes=30))
    assert emails[1]["subject"] == "6 novidades no SUAP"
    for trecho in (
        "Almoço de 04/05/2026. Agora: Deferida (antes era Pendente).",
        "O auxílio foi suspenso.",
        "Tópico novo em Matemática",
        "Aula de revisão. De: Professora Teste",
        "Resposta no seu tópico em Matemática",
        "Dúvida na lista. De: Colega Teste",
        "Seminário final. Data: 10/06/2026. Diário: Matemática. Peso: 2.",
        "Refeições: almoço (segunda, terca), jantar (quarta).",
    ):
        assert trecho in emails[1]["text"]
    await cenario.rodar(timedelta(hours=3))
    assert len(emails) == 2


async def test_so_restaurante_ligado_nao_consulta_os_diarios(cenario):
    desligados = {t: t is TipoAviso.FALTA_RESTAURANTE for t in TipoAviso}
    await cenario.alunos.atualizar(cenario.aluno_id, preferencias=desligados)
    await cenario.rodar()
    assert set(cenario.suap.chamadas) == {"/api/v2/restaurante/frequencia/"}


@pytest.mark.parametrize("status", [400, 422])
async def test_filtro_recusado_nao_pausa_as_outras_consultas(cenario, status):
    cenario.suap.status["falta-alimentacao"] = status
    for _ in range(4):
        await cenario.rodar(MEIA_HORA)
    assert cenario.suap.chamadas["/api/ensino/meu-boletim/2026/1/"] == 4


async def test_resposta_null_no_restaurante_nao_e_erro(cenario, emails):
    cenario.suap.rotas["/api/v2/restaurante/frequencia/"] = None
    await cenario.rodar()
    cenario.suap.publicar("antes")
    await cenario.rodar(MEIA_HORA)
    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    assert "Bloqueio no restaurante" in emails[0]["text"]


async def test_justificativas_pedem_o_intervalo_com_as_duas_datas():
    pedidos = []

    def responder(pedido):
        pedidos.append(pedido.url.params)
        return httpx.Response(200, json=VAZIO)

    async with httpx.AsyncClient(
        base_url="https://suap.teste", transport=httpx.MockTransport(responder)
    ) as http:
        await SuapConsultaAdapter(http, pausa=0).consultar(Fonte.JUSTIFICATIVAS, "atual", "a")
    hoje = datetime.now(UTC).date()
    assert dict(pedidos[0]) == {
        "data_inicio": (hoje - timedelta(days=90)).isoformat(),
        "data_fim": (hoje + timedelta(days=30)).isoformat(),
        "page": "1",
    }


async def test_falha_no_envio_repete_o_mesmo_lote(cenario, emails, monkeypatch):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    chaves = []

    async def recusar(mensagem, opcoes):
        chaves.append(opcoes["idempotency_key"])
        raise ResendError(500, "application_error", "aluna@example.com", "")

    enviar = resend.Emails.send_async
    with monkeypatch.context() as m:
        m.setattr(resend.Emails, "send_async", recusar)
        await cenario.rodar(MEIA_HORA)
    assert await cenario.sql("SELECT 1 FROM eventos WHERE enviado_em IS NULL")

    # Um aviso que surge no meio vai em outro e-mail, para não mudar o conteúdo do primeiro
    boletim = cenario.suap.rotas["/api/ensino/meu-boletim/2026/1/"]
    boletim["results"][0]["nota_etapa_3"] = {"nota": 90, "faltas": 0}
    assert resend.Emails.send_async is enviar
    await cenario.rodar(MEIA_HORA)
    assert len(emails) == 2
    assert chaves[0] in {e["idempotency_key"] for e in emails}
    assert not await cenario.sql("SELECT 1 FROM eventos WHERE enviado_em IS NULL")


async def test_duas_execucoes_juntas_geram_um_aviso_so(config, cenario, emails):
    await cenario.rodar()
    cenario.suap.publicar("depois")

    engine = criar_engine(cenario.url)
    snapshots = SnapshotRepositoryAdapter(criar_fabrica_sessao(engine))
    lida = next(iter((await snapshots.obter(cenario.aluno_id)).values()))
    depois = cenario.agora + MEIA_HORA
    nova = Snapshot(lida.fonte, lida.chave, lida.dados, depois, depois)
    assert await snapshots.salvar(cenario.aluno_id, lida, nova, [Evento("nota", "a")])
    assert not await snapshots.salvar(cenario.aluno_id, lida, nova, [Evento("nota", "b")])
    await engine.dispose()
    assert [e["chave_unica"] for e in await cenario.sql("SELECT chave_unica FROM eventos")] == ["a"]


async def test_renova_o_token_perto_de_vencer_e_guarda_o_novo(config, emails):
    async with preparar(config, validade=timedelta(minutes=5)) as cenario:
        await cenario.rodar()
        await cenario.rodar(MEIA_HORA)
        assert cenario.suap.renovacoes == 1
        tokens = await cenario.alunos.obter_tokens(cenario.aluno_id)
        assert (tokens.access_token, tokens.refresh_token) == ("acesso-1", "renovacao-1")


async def test_401_renova_uma_vez_e_continua(cenario):
    cenario.suap.token_valido = "outro"
    await cenario.rodar()
    assert cenario.suap.renovacoes == 1
    assert cenario.suap.chamadas["/api/ensino/diarios/501/materiais/"] == 1


async def test_renovacao_recusada_pede_novo_login_uma_vez_so(config, emails):
    async with preparar(config, validade=timedelta(minutes=5)) as cenario:
        cenario.suap.erro_renovacao = (400, "invalid_grant")
        await cenario.rodar()
        await cenario.rodar(MEIA_HORA)
        (email,) = emails
        assert email["subject"].startswith("Entre de novo")
        assert "http://testserver/auth/login" in email["text"]
        (aluno,) = await cenario.sql("SELECT status FROM alunos")
        assert aluno["status"] == "precisa_login"
        assert cenario.suap.chamadas["/o/token/"] == 1


async def test_problema_no_app_oauth_nao_derruba_os_alunos(config, emails):
    async with preparar(config, validade=timedelta(minutes=5)) as cenario:
        cenario.suap.erro_renovacao = (401, "invalid_client")
        await cenario.rodar()
        (aluno,) = await cenario.sql("SELECT status FROM alunos")
        assert aluno["status"] == "ativo"
        assert emails == []


async def test_login_novo_no_meio_do_ciclo_nao_e_desfeito(cenario):

    velhos = TokensSuap("x", "y", cenario.agora - timedelta(days=1))
    await cenario.alunos.pedir_novo_login(cenario.aluno_id, velhos, Evento("precisa_login", "k"))
    await cenario.alunos.trocar_tokens(cenario.aluno_id, velhos, velhos)
    (aluno,) = await cenario.sql("SELECT status FROM alunos")
    assert aluno["status"] == "ativo"
    assert (await cenario.alunos.obter_tokens(cenario.aluno_id)).access_token == "acesso-0"


async def test_rota_negada_adia_so_aquela_fonte(cenario, emails):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    cenario.suap.status["materiais"] = 403
    await cenario.rodar(MEIA_HORA)
    assert "Material" not in emails[0]["text"]
    assert "Trabalho novo" in emails[0]["text"]
    await cenario.rodar(MEIA_HORA)
    assert cenario.suap.chamadas["/api/ensino/diarios/501/materiais/"] == 2
    # A foto antiga foi mantida: quando a rota volta, o aviso sai
    cenario.suap.status.clear()
    await cenario.rodar(timedelta(days=1))
    assert "Slides 2" in emails[-1]["text"]


async def test_suap_fora_do_ar_pausa_com_espera_crescente(cenario, emails):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    cenario.suap.status[""] = 502
    total = cenario.suap.chamadas.total
    antes = total()
    await cenario.rodar(MEIA_HORA)
    assert total() - antes == 3
    await cenario.rodar(MEIA_HORA)
    assert total() - antes == 6
    await cenario.rodar(MEIA_HORA)  # a segunda pausa dura uma hora
    assert total() - antes == 6
    cenario.suap.status.clear()
    await cenario.rodar(MEIA_HORA)
    assert len(emails) == 1
    assert len(await cenario.sql("SELECT 1 FROM ciclos")) == 5


async def test_limite_de_chamadas_para_o_ciclo_na_hora(cenario):
    cenario.suap.status[""] = 429
    await cenario.rodar()
    assert cenario.suap.chamadas.total() == 1


async def test_formato_mudado_nao_apaga_a_foto(cenario, emails):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    certo = cenario.suap.rotas["/api/ensino/meu-boletim/2026/1/"]
    cenario.suap.rotas["/api/ensino/meu-boletim/2026/1/"] = {**VAZIO, "results": [{"novo": 1}]}
    await cenario.rodar(MEIA_HORA)
    assert "Nota" not in emails[0]["text"]
    cenario.suap.rotas["/api/ensino/meu-boletim/2026/1/"] = certo
    await cenario.rodar(MEIA_HORA)
    assert "Nota nova em Matemática" in emails[1]["text"]


async def test_segue_as_paginas(cenario, emails):
    await cenario.rodar()
    rota = "/api/ensino/mensagens/entrada/nao-lidas/"
    primeira, segunda = ler("mensagens_antes"), ler("mensagens_depois")
    original = cenario.suap.__class__.__call__

    def paginado(pedido):
        if pedido.url.path == rota:
            ultima = pedido.url.params["page"] == "2"
            outro = "http://outro.teste/roubar"
            return httpx.Response(200, json=segunda if ultima else {**primeira, "next": outro})
        return original(cenario.suap, pedido)

    async with httpx.AsyncClient(
        base_url="https://suap.teste", transport=httpx.MockTransport(paginado)
    ) as http:
        dados = await SuapConsultaAdapter(http, pausa=0).consultar(
            Fonte.MENSAGENS, "atual", "acesso-0"
        )
    assert set(dados) == {"1", "2"}


async def test_preferencia_desligada_nao_consulta_e_religada_comeca_do_zero(cenario, emails):
    await cenario.rodar()
    await cenario.alunos.atualizar(cenario.aluno_id, preferencias={TipoAviso.MENSAGEM: False})
    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    assert cenario.suap.chamadas["/api/ensino/mensagens/entrada/nao-lidas/"] == 1
    await cenario.alunos.atualizar(cenario.aluno_id, preferencias={TipoAviso.MENSAGEM: True})
    await cenario.rodar(MEIA_HORA)
    assert len(emails) == 1
    assert "Mensagem nova" not in emails[0]["text"]


async def test_pausado_nao_e_consultado_nem_recebe(cenario, emails):
    await cenario.rodar()
    antes = cenario.suap.chamadas.total()
    cenario.suap.publicar("depois")
    await cenario.sql("UPDATE alunos SET status = 'pausado'")
    await cenario.rodar(MEIA_HORA)
    assert cenario.suap.chamadas.total() == antes
    assert emails == []


async def test_apagar_o_aluno_apaga_tudo_dele(cenario):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    await cenario.sql("DELETE FROM alunos")
    assert not await cenario.sql(
        "SELECT aluno_id FROM snapshots UNION SELECT aluno_id FROM eventos"
    )


async def test_eventos_antigos_sao_apagados(cenario):
    await cenario.rodar()
    cenario.suap.publicar("depois")
    await cenario.rodar(MEIA_HORA)
    await cenario.sql("UPDATE eventos SET criado_em = now() - interval '91 days'")
    await cenario.rodar(MEIA_HORA)
    assert not await cenario.sql("SELECT 1 FROM eventos")


async def test_saude_do_worker(config, cenario):
    with TestClient(criar_app(config)) as cliente:
        assert cliente.get("/health/worker").status_code == 503
        await cenario.rodar()
        assert cliente.get("/health/worker").json() == {"status": "ok"}
        await cenario.sql("UPDATE ciclos SET terminado_em = now() - interval '36 minutes'")
        assert cliente.get("/health/worker").status_code == 503
        assert cliente.get("/health").status_code == 200


def as_horas(cenario, hora: int, minuto: int = 0, dias: int = 1) -> None:
    """Leva o relógio para a hora de Fortaleza, `dias` depois de hoje."""
    dia = datetime.now(FUSO).date() + timedelta(days=dias)
    cenario.agora = datetime.combine(dia, time(hora, minuto), FUSO).astimezone(UTC)


def marcar(cenario, dias: int) -> None:
    """Põe um trabalho, uma avaliação e um fim de etapa para `dias` depois de amanhã."""
    data = (datetime.now(FUSO).date() + timedelta(days=1 + dias)).isoformat()
    rotas = cenario.suap.rotas
    rotas["/api/ensino/diarios/501/trabalhos/"]["results"][0]["data_limite"] = data
    rotas["/api/ensino/minhas-proximas-avaliacoes/"]["results"][0]["data"] = data
    rotas["/api/ensino/meu-calendario-academico/2026/1/"]["data_fim_etapa_1"] = data


async def test_resumo_sai_uma_vez_na_hora_escolhida_sem_chamar_o_suap(cenario, emails):
    marcar(cenario, dias=1)
    as_horas(cenario, 6, 50)
    await cenario.rodar()
    chamadas = cenario.suap.chamadas.total()
    await cenario.resumo.executar()
    assert emails == []

    as_horas(cenario, 7)
    await cenario.resumo.executar()
    (email,) = emails
    assert email["subject"] == "Seu resumo do dia: 4 lembretes"
    for trecho in (
        "Prazo de trabalho em Matemática",
        "Lista 1. Prazo: amanhã, ",
        "Prova 1. Data: amanhã, ",
        "Agora: 78%, abaixo de 80%.",
        "Fim da etapa 1",
    ):
        assert trecho in email["text"]
        assert trecho in email["html"]

    # Nem mudar a hora nem rodar de novo repete o resumo do dia
    await cenario.alunos.atualizar(cenario.aluno_id, hora_resumo=time(18, 0))
    as_horas(cenario, 18, 1)
    await cenario.resumo.executar()
    assert len(emails) == 1
    assert cenario.suap.chamadas.total() == chamadas

    # No dia do prazo só o trabalho lembra outra vez
    as_horas(cenario, 18, dias=2)
    await cenario.resumo.executar()
    assert emails[1]["subject"] == "Seu resumo do dia: 1 lembrete"
    assert "Lista 1. Prazo: hoje, " in emails[1]["text"]


async def test_duas_execucoes_do_resumo_juntas_mandam_um_email_so(cenario, emails):
    marcar(cenario, dias=1)
    as_horas(cenario, 8)
    await cenario.rodar()
    await asyncio.gather(cenario.resumo.executar(), cenario.resumo.executar())
    assert len({email["idempotency_key"] for email in emails}) == 1
    assert len(await cenario.sql("SELECT 1 FROM eventos")) == 4


@pytest.mark.parametrize("campo", ["status = 'pausado'", "email_aviso = NULL"])
async def test_quem_nao_recebe_nao_acumula_lembretes(cenario, emails, campo):
    marcar(cenario, dias=1)
    as_horas(cenario, 8)
    await cenario.rodar()
    await cenario.sql(f"UPDATE alunos SET {campo}")
    await cenario.resumo.executar()
    assert emails == []
    assert not await cenario.sql("SELECT 1 FROM eventos")


async def test_resumo_que_falhou_sai_no_ciclo_seguinte_mas_nao_no_outro_dia(
    cenario, emails, monkeypatch
):
    async def recusar(*_):
        raise ResendError(500, "application_error", "falha", "")

    marcar(cenario, dias=1)
    as_horas(cenario, 8)
    await cenario.rodar()
    with monkeypatch.context() as m:
        m.setattr(resend.Emails, "send_async", recusar)
        await cenario.resumo.executar()
    await cenario.rodar(MEIA_HORA)
    assert len(emails) == 1

    await cenario.sql("UPDATE eventos SET enviado_em = NULL")
    as_horas(cenario, 5, dias=2)
    await cenario.rodar()
    assert len(emails) == 1


async def test_lembrete_que_nao_saiu_no_dia_e_montado_de_novo_no_seguinte(
    cenario, emails, monkeypatch
):
    async def recusar(*_):
        raise ResendError(500, "application_error", "falha", "")

    marcar(cenario, dias=2)
    as_horas(cenario, 8)
    await cenario.rodar()
    with monkeypatch.context() as m:
        m.setattr(resend.Emails, "send_async", recusar)
        await cenario.resumo.executar()
    as_horas(cenario, 8, dias=2)
    await cenario.resumo.executar()
    (email,) = emails
    for trecho in ("abaixo de 80%", "Fim da etapa 1", "Prazo: amanhã"):
        assert trecho in email["text"]
    assert email["subject"] == "Seu resumo do dia: 4 lembretes"


async def test_avisos_e_resumo_vao_em_emails_separados(cenario, emails, monkeypatch):
    marcar(cenario, dias=1)
    as_horas(cenario, 8)
    await cenario.rodar()
    cenario.suap.publicar("depois")

    async def recusar(*_):
        raise ResendError(500, "application_error", "falha", "")

    with monkeypatch.context() as m:
        m.setattr(resend.Emails, "send_async", recusar)
        await cenario.resumo.executar()
    await cenario.rodar(MEIA_HORA)
    assert sorted(e["subject"] for e in emails) == [
        "9 novidades no SUAP",
        "Seu resumo do dia: 4 lembretes",
    ]


async def test_lembrete_desligado_nao_consulta_nem_avisa(cenario, emails):
    ligados = {t: t is TipoAviso.PRAZO_TRABALHO for t in TipoAviso}
    await cenario.alunos.atualizar(cenario.aluno_id, preferencias=ligados)
    marcar(cenario, dias=1)
    as_horas(cenario, 8)
    await cenario.rodar()
    # O lembrete precisa da foto dos trabalhos mesmo com o aviso de trabalho novo desligado
    assert set(cenario.suap.chamadas) == {
        "/api/ensino/meus-periodos-letivos/",
        "/api/ensino/diarios/2027.1/",
        "/api/ensino/diarios/2026.1/",
        "/api/ensino/diarios/501/trabalhos/",
    }
    await cenario.resumo.executar()
    assert emails[0]["subject"] == "Seu resumo do dia: 1 lembrete"


async def test_frequencia_a_cada_3_horas_e_calendario_uma_vez_por_dia(cenario):
    chamadas = cenario.suap.chamadas
    await cenario.rodar()
    await cenario.rodar(MEIA_HORA)
    assert chamadas["/api/ensino/frequencia-periodo-letivo/2026/1/"] == 1
    await cenario.rodar(timedelta(hours=2, minutes=30))
    assert chamadas["/api/ensino/frequencia-periodo-letivo/2026/1/"] == 2
    assert chamadas["/api/ensino/meu-calendario-academico/2026/1/"] == 1
    await cenario.rodar(timedelta(days=1))
    assert chamadas["/api/ensino/meu-calendario-academico/2026/1/"] == 2


async def test_frequencia_baixa_nao_repete_depois_da_limpeza_de_90_dias(cenario, emails):
    marcar(cenario, dias=1)
    as_horas(cenario, 8)
    await cenario.rodar()
    await cenario.resumo.executar()
    await cenario.sql("UPDATE eventos SET criado_em = criado_em - interval '91 days'")
    await cenario.rodar(MEIA_HORA)
    (evento,) = await cenario.sql("SELECT chave_unica FROM eventos")
    assert evento["chave_unica"] == "frequencia_baixa:2026.1:geral:80"
    as_horas(cenario, 8, dias=4)
    await cenario.resumo.executar()
    assert len(emails) == 1
