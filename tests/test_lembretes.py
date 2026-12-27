import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from suape.application.erros import RespostaInesperada
from suape.domain.datas import ler_data
from suape.domain.fonte import Fonte
from suape.domain.reminders import frequencia_baixa
from suape.domain.reminders.registro import FONTES_POR_LEMBRETE, gerar_lembretes
from suape.domain.snapshot import Snapshot, juntar
from suape.domain.tipo_aviso import GrupoAviso, TipoAviso
from suape.infrastructure.config import Config
from suape.infrastructure.suap.sources import calendario, frequencia

AGORA = datetime(2026, 5, 19, 10, tzinfo=UTC)
HOJE = AGORA.date()


def ler(nome: str) -> dict:
    caminho = Path(__file__).parent / f"fixtures/{nome}.json"
    return json.loads(caminho.read_text(encoding="utf-8"))


def fotos(**dados) -> dict:
    """Uma foto por fonte, com o período 2026.1 e o diário 501."""
    chaves = {"trabalhos": "501", "avaliacoes": "atual", "diarios": "atual"}
    dados = {"diarios": {"periodo": "2026.1", "diarios": {"501": "Matemática"}}, **dados}
    prontas = [
        Snapshot(Fonte(nome), chaves.get(nome, "2026.1"), conteudo, AGORA, AGORA)
        for nome, conteudo in dados.items()
    ]
    return {(foto.fonte, foto.chave): foto for foto in prontas}


def lembrar(hoje: date = HOJE, ja_avisados=(), **dados) -> dict:
    eventos = gerar_lembretes(fotos(**dados), tuple(TipoAviso), hoje, (80, 75), ja_avisados)
    return {evento.chave_unica: evento.payload for evento in eventos}


def trabalho(data: str | None, **campos) -> dict:
    return {"7": {"titulo": "Lista", "data_limite": data, "expirado": False, "url": None, **campos}}


def disciplina(valor, faltas=10, situacao="Matriculado") -> dict:
    return {"disciplina": "Física", "frequencia": valor, "faltas": faltas, "situacao": situacao}


def test_todo_lembrete_tem_fonte():
    lembretes = {tipo for tipo in TipoAviso if tipo.grupo is GrupoAviso.LEMBRETES}
    assert set(FONTES_POR_LEMBRETE) == lembretes


def test_sem_nenhuma_foto_nao_ha_lembrete():
    assert gerar_lembretes({}, tuple(TipoAviso), HOJE, (80, 75), ()) == []


@pytest.mark.parametrize(
    ("dia", "esperado"),
    [
        (18, set()),
        (19, {"prazo:7:2026-05-20:vespera"}),
        (20, {"prazo:7:2026-05-20:dia"}),
        (21, set()),
    ],
)
def test_prazo_na_vespera_e_no_dia(dia, esperado):
    assert set(lembrar(date(2026, 5, dia), trabalhos=trabalho("2026-05-20"))) == esperado


def test_prazo_adiado_lembra_de_novo():
    antes = lembrar(date(2026, 5, 19), trabalhos=trabalho("2026-05-20"))
    depois = lembrar(date(2026, 5, 26), trabalhos=trabalho("2026-05-27"))
    assert not antes.keys() & depois.keys()


def test_trabalho_expirado_sem_prazo_ou_que_sumiu_nao_lembra():
    assert not lembrar(trabalhos=trabalho("2026-05-19", expirado=True))
    assert not lembrar(trabalhos=trabalho(None))
    assert not lembrar(trabalhos={"7": {}})


def test_foto_antiga_sem_o_campo_expirado_ainda_serve():
    antiga = trabalho("2026-05-20")
    del antiga["7"]["expirado"]
    assert lembrar(trabalhos=antiga)


def test_avaliacao_na_vespera_uma_vez_so():
    provas = {"3": {"nome": "Prova", "data": "2026-05-20", "diario": None, "peso": None}}
    chave = "avaliacao_chegando:3:2026-05-20"
    assert set(lembrar(date(2026, 5, 18), avaliacoes=provas)) == set()
    assert set(lembrar(date(2026, 5, 19), avaliacoes=provas)) == {chave}
    # Se a véspera falhou, o dia usa a mesma chave
    assert set(lembrar(date(2026, 5, 20), avaliacoes=provas)) == {chave}


def test_calendario_avisa_a_partir_de_3_dias_antes():
    datas = calendario.normalizar(ler("calendario"))
    inicio, fim = "calendario:inicio_trancamento:2026-05-18", "calendario:fim_etapa_1:2026-05-20"
    assert set(lembrar(date(2026, 5, 14), calendario=datas)) == set()
    assert set(lembrar(date(2026, 5, 15), calendario=datas)) == {inicio}
    assert set(lembrar(date(2026, 5, 17), calendario=datas)) == {inicio, fim}
    assert set(lembrar(date(2026, 5, 21), calendario=datas)) == set()


def test_calendario_guarda_so_as_datas_usadas():
    assert "PRIVADO" not in json.dumps(calendario.normalizar(ler("calendario")))


@pytest.mark.parametrize(
    ("valor", "limite"), [(80, None), (79.9, 80), (75, 80), ("74,5", 75), (None, None)]
)
def test_frequencia_abaixo_de_cada_limite(valor, limite):
    lembretes = lembrar(boletim={"1001": disciplina(valor)})
    assert set(lembretes) == ({f"frequencia_baixa:2026.1:1001:{limite}"} if limite else set())


def test_frequencia_avisa_cada_limite_uma_vez_e_nao_ao_subir():
    avisados: set[str] = set()
    vistos = []
    for valor in (79, 78, 74, 78, 70):
        novos = lembrar(boletim={"1001": disciplina(valor)}, ja_avisados=avisados)
        avisados |= novos.keys()
        vistos.append([dados["limite"] for dados in novos.values()])
    assert vistos == [[80], [], [75], [], []]


def test_frequencia_que_cai_direto_abaixo_do_menor_limite_avisa_so_esse():
    direto = lembrar(boletim={"1001": disciplina(60)})
    assert [dados["limite"] for dados in direto.values()] == [75]
    assert not lembrar(boletim={"1001": disciplina(78)}, ja_avisados=set(direto))


def test_frequencia_sem_falta_ou_de_disciplina_encerrada_nao_avisa():
    assert not lembrar(boletim={"1001": disciplina(0, faltas=0)})
    assert not lembrar(boletim={"1001": disciplina(60, situacao="Trancado")})
    assert not lembrar(frequencia={"percentual": 0, "faltas": 0})


def test_frequencia_geral_e_da_disciplina_sao_lembretes_diferentes():
    geral = frequencia.normalizar(ler("frequencia"))
    lembretes = lembrar(frequencia=geral, boletim={"1001": disciplina(78)})
    assert len(lembretes) == 2
    assert f"frequencia_baixa:2026.1:{frequencia_baixa.GERAL}:80" in lembretes


@pytest.mark.parametrize("valor", [None, "78", True])
def test_frequencia_com_outro_tipo_e_erro(valor):
    with pytest.raises(RespostaInesperada, match="percentual_frequencia"):
        frequencia.normalizar({"total_faltas": 1, "percentual_frequencia": valor})


def test_resposta_null_nao_apaga_o_calendario():
    datas = calendario.normalizar(ler("calendario"))
    assert juntar(Fonte.CALENDARIO, datas, {}) == datas


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("2026-05-20", date(2026, 5, 20)),
        ("2026-05-20T23:59:00", date(2026, 5, 20)),
        # 23:59 em Fortaleza
        ("2026-05-21T02:59:00Z", date(2026, 5, 20)),
        ("20/05/2026", date(2026, 5, 20)),
        ("20/05/2026 23:59", date(2026, 5, 20)),
        ("em breve", None),
        ("31/02/2026", None),
        (None, None),
    ],
)
def test_ler_data(valor, esperado):
    assert ler_data(valor) == esperado


def test_limites_de_frequencia_vem_do_ambiente(monkeypatch, config):
    assert config.limites_frequencia == (80, 75)
    base = {"_env_file": None, "database_url": "x", "chaves_cifra": "x"}
    monkeypatch.setenv("LIMITES_FREQUENCIA", "[90, 75]")
    assert Config(**base).limites_frequencia == (90, 75)
    monkeypatch.setenv("LIMITES_FREQUENCIA", "[0]")
    with pytest.raises(ValidationError):
        Config(**base)
