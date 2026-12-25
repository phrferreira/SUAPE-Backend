import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from suape.application.erros import RespostaInesperada
from suape.domain.alerts.registro import gerar_eventos
from suape.domain.diarios import atualizar_diarios, periodos_do_boletim
from suape.domain.fonte import Fonte
from suape.domain.snapshot import Snapshot, juntar
from suape.domain.tipo_aviso import TipoAviso
from suape.infrastructure.suap.sources import boletim, materiais, mensagens, trabalhos
from suape.infrastructure.suap.sources.campos import nota

AGORA = datetime(2026, 5, 4, 12, tzinfo=UTC)
MODULOS = {
    Fonte.BOLETIM: boletim,
    Fonte.TRABALHOS: trabalhos,
    Fonte.MATERIAIS: materiais,
    Fonte.MENSAGENS: mensagens,
}


def ler(nome: str) -> list:
    caminho = Path(__file__).parent / f"fixtures/{nome}.json"
    return json.loads(caminho.read_text(encoding="utf-8"))["results"]


def dados(fonte: Fonte, momento: str) -> dict:
    return MODULOS[fonte].normalizar(ler(f"{fonte}_{momento}"))


def foto(fonte: Fonte, conteudo: dict | None, quando: datetime = AGORA) -> Snapshot:
    return Snapshot(fonte, "x", conteudo, quando, quando)


def comparar(fonte, antigo, novo, ligados=tuple(TipoAviso), quando=AGORA):
    return gerar_eventos(foto(fonte, antigo, quando), novo, ligados, {})


@pytest.mark.parametrize(
    ("fonte", "esperado"),
    [
        (
            Fonte.BOLETIM,
            {
                "nota:1001:etapa_1:75",
                "nota:1001:etapa_2:85",
                "situacao:1002:Aprovado",
                "falta_disciplina:1001:4",
            },
        ),
        (Fonte.TRABALHOS, {"trabalho:2"}),
        (Fonte.MATERIAIS, {"material:2"}),
        (Fonte.MENSAGENS, {"mensagem:2"}),
    ],
)
def test_compara_as_duas_fixtures(fonte, esperado):
    antes, depois = dados(fonte, "antes"), dados(fonte, "depois")
    eventos = comparar(fonte, antes, depois)
    assert {e.chave_unica.removesuffix(f":{AGORA.isoformat()}") for e in eventos} == esperado
    # A mesma mudança não aparece de novo depois de guardada
    assert comparar(fonte, juntar(fonte, antes, depois), depois) == []


@pytest.mark.parametrize("fonte", MODULOS)
def test_primeira_foto_nao_avisa(fonte):
    depois = dados(fonte, "depois")
    assert gerar_eventos(None, depois, tuple(TipoAviso), {}) == []
    assert comparar(fonte, None, depois) == []


@pytest.mark.parametrize("fonte", MODULOS)
def test_resposta_vazia_nao_avisa_nem_faz_avisar_de_novo(fonte):
    antes = dados(fonte, "antes")
    assert comparar(fonte, antes, {}) == []
    assert comparar(fonte, juntar(fonte, antes, {}), antes) == []


def test_aviso_desligado_nao_gera_evento():
    antes, depois = dados(Fonte.BOLETIM, "antes"), dados(Fonte.BOLETIM, "depois")
    eventos = comparar(Fonte.BOLETIM, antes, depois, ligados={TipoAviso.SITUACAO})
    assert [e.tipo for e in eventos] == ["situacao"]


def test_nota_que_volta_ao_valor_antigo_avisa_as_duas_vezes():
    oito, nove = dados(Fonte.BOLETIM, "antes"), dados(Fonte.BOLETIM, "antes")
    oito["1001"]["notas"]["etapa_1"] = "8"
    nove["1001"]["notas"]["etapa_1"] = "9"
    chaves = set()
    for hora, (antes, depois) in enumerate([(oito, nove), (nove, oito), (oito, nove)]):
        quando = AGORA + timedelta(hours=hora)
        (evento,) = comparar(Fonte.BOLETIM, antes, depois, quando=quando)
        chaves.add(evento.chave_unica)
    assert len(chaves) == 3


def test_nota_que_some_por_um_instante_nao_avisa():
    antes, sem_nota = dados(Fonte.BOLETIM, "antes"), dados(Fonte.BOLETIM, "antes")
    sem_nota["1001"]["notas"]["etapa_1"] = None
    assert comparar(Fonte.BOLETIM, antes, sem_nota) == []
    assert comparar(Fonte.BOLETIM, juntar(Fonte.BOLETIM, antes, sem_nota), antes) == []


def test_falta_corrigida_para_menos_nao_avisa():
    antes, menos = dados(Fonte.BOLETIM, "antes"), dados(Fonte.BOLETIM, "antes")
    menos["1001"]["faltas"] = 1
    assert comparar(Fonte.BOLETIM, antes, menos) == []


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(85, "85"), ("8,50", "8,5"), (8.5, "8,5"), ("100", "100"), (0, "0")]
    + [(None, None), ("", None), ("-", None), ("Dispensado", "Dispensado")],
)
def test_nota_tem_um_formato_so(valor, esperado):
    assert nota(valor) == esperado


@pytest.mark.parametrize("campo", ["codigo_diario", "situacao", "numero_faltas", "disciplina"])
def test_campo_que_mudou_de_nome_e_erro_e_nao_silencio(campo):
    itens = ler("boletim_antes")
    del itens[0][campo]
    with pytest.raises(RespostaInesperada, match=campo):
        boletim.normalizar(itens)


def test_mensagem_guarda_so_o_necessario():
    assert "CONTEUDO" not in json.dumps(dados(Fonte.MENSAGENS, "depois"))


def test_periodo_anterior_continua_no_boletim_por_60_dias():
    um = {"periodo": "2026.1", "diarios": {"1": "A"}}
    dois = {"periodo": "2027.1", "diarios": {"2": "B"}}
    inicio = atualizar_diarios(None, um, AGORA)
    assert periodos_do_boletim(inicio, AGORA) == ["2026.1"]
    trocou = atualizar_diarios(inicio, dois, AGORA)
    assert periodos_do_boletim(trocou, AGORA + timedelta(days=59)) == ["2027.1", "2026.1"]
    assert periodos_do_boletim(trocou, AGORA + timedelta(days=61)) == ["2027.1"]
    # Resposta vazia ou período que recua não apaga o que já se sabia
    assert atualizar_diarios(trocou, um, AGORA) == trocou
    assert atualizar_diarios(trocou, {"periodo": None, "diarios": {}}, AGORA) == trocou
