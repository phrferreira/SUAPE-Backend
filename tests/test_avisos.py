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
from suape.infrastructure.suap.sources import (
    auxilio,
    avaliacoes,
    boletim,
    justificativas,
    materiais,
    mensagens,
    restaurante,
    topicos,
    trabalhos,
)
from suape.infrastructure.suap.sources.campos import nota

AGORA = datetime(2026, 5, 4, 12, tzinfo=UTC)
MODULOS = {
    Fonte.BOLETIM: boletim,
    Fonte.TRABALHOS: trabalhos,
    Fonte.MATERIAIS: materiais,
    Fonte.TOPICOS: topicos,
    Fonte.MENSAGENS: mensagens,
    Fonte.AVALIACOES: avaliacoes,
    Fonte.RESTAURANTE: restaurante,
    Fonte.JUSTIFICATIVAS: justificativas,
    Fonte.AUXILIO: auxilio,
}


def ler(nome: str) -> list | dict:
    caminho = Path(__file__).parent / f"fixtures/{nome}.json"
    resposta = json.loads(caminho.read_text(encoding="utf-8"))
    return resposta.get("results", resposta)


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
        (Fonte.TOPICOS, {"topico:topico:3", "topico:resposta:12"}),
        (Fonte.MENSAGENS, {"mensagem:2"}),
        (Fonte.AVALIACOES, {"avaliacao:2"}),
        (Fonte.RESTAURANTE, {"falta_restaurante:2026-05-06:almoco", "bloqueio_restaurante"}),
        (Fonte.JUSTIFICATIVAS, {"justificativa:1:Deferida"}),
        (
            Fonte.AUXILIO,
            {"auxilio_alimentacao:suspenso", "auxilio_alimentacao:refeicoes"},
        ),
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


def test_forum_nao_guarda_o_texto_das_pessoas():
    assert "PRIVADO" not in json.dumps(dados(Fonte.TOPICOS, "depois"))


def test_topico_do_aluno_que_ja_aparece_respondido_avisa_a_resposta():
    depois = dados(Fonte.TOPICOS, "depois")
    eventos = comparar(Fonte.TOPICOS, {}, {"1": depois["1"]})
    # A resposta 13 é do próprio aluno
    assert {e.chave_unica for e in eventos} == {"topico:resposta:11", "topico:resposta:12"}


def test_resposta_que_some_e_volta_nao_avisa_de_novo():
    completo, sem_resposta = dados(Fonte.TOPICOS, "depois"), dados(Fonte.TOPICOS, "depois")
    sem_resposta["1"]["respostas"] = {}
    juntos = juntar(Fonte.TOPICOS, completo, sem_resposta)
    assert comparar(Fonte.TOPICOS, juntos, completo) == []


def test_topico_e_resposta_com_o_mesmo_id_sao_avisos_diferentes():
    outro = {"titulo": "A", "usuario": "X", "proprio": False, "respostas": {}}
    meu = {**outro, "proprio": True, "respostas": {"7": {"usuario": "X", "proprio": False}}}
    eventos = comparar(Fonte.TOPICOS, {}, {"7": outro, "8": meu})
    assert len({e.chave_unica for e in eventos}) == 2


def test_forum_sem_o_campo_proprio_usa_o_padrao_da_documentacao():
    itens = ler("topicos_antes")
    for item in itens:
        del item["proprio"]
    assert not any(topico["proprio"] for topico in topicos.normalizar(itens).values())


def test_avaliacao_sem_data_so_avisa_quando_for_marcada():
    itens = ler("avaliacoes_depois")
    itens[1]["data"] = None
    antes, sem_data = dados(Fonte.AVALIACOES, "antes"), avaliacoes.normalizar(itens)
    assert comparar(Fonte.AVALIACOES, antes, sem_data) == []
    juntos = juntar(Fonte.AVALIACOES, antes, sem_data)
    (evento,) = comparar(Fonte.AVALIACOES, juntos, dados(Fonte.AVALIACOES, "depois"))
    assert evento.chave_unica == "avaliacao:2"


def test_justificativa_nao_guarda_o_texto_do_aluno():
    assert "PRIVADO" not in json.dumps(dados(Fonte.JUSTIFICATIVAS, "depois"))


def test_primeira_resposta_depois_de_null_tambem_e_silenciosa():
    for fonte in (Fonte.RESTAURANTE, Fonte.JUSTIFICATIVAS, Fonte.AUXILIO):
        assert comparar(fonte, {}, dados(fonte, "depois")) == []


def test_situacao_desconhecida_no_restaurante_nao_avisa_ate_ser_entendida():
    resposta = ler("restaurante_depois")
    resposta["dias"][2]["situacao"] = "novidade"
    antes, depois = dados(Fonte.RESTAURANTE, "antes"), restaurante.normalizar(resposta)
    eventos = comparar(Fonte.RESTAURANTE, antes, depois)
    assert [e.tipo for e in eventos] == ["bloqueio_restaurante"]
    # A foto não guardou o dia: com o valor corrigido, o aviso sai
    juntos = juntar(Fonte.RESTAURANTE, antes, depois)
    (evento,) = comparar(Fonte.RESTAURANTE, juntos, dados(Fonte.RESTAURANTE, "depois"))
    assert evento.tipo == "falta_restaurante"


def test_bloqueio_novo_depois_de_desbloquear_avisa_outra_vez():
    livre, preso = dados(Fonte.RESTAURANTE, "antes"), dados(Fonte.RESTAURANTE, "depois")
    ligados = {TipoAviso.BLOQUEIO_RESTAURANTE}
    chaves = set()
    for hora, (antes, depois) in enumerate([(livre, preso), (preso, livre), (livre, preso)]):
        quando = AGORA + timedelta(hours=hora)
        chaves |= {
            e.chave_unica for e in comparar(Fonte.RESTAURANTE, antes, depois, ligados, quando)
        }
    assert len(chaves) == 2


def test_virada_do_mes_nao_repete_faltas():
    maio, junho = dados(Fonte.RESTAURANTE, "antes"), dados(Fonte.RESTAURANTE, "antes")
    junho["faltas"] = {}
    assert comparar(Fonte.RESTAURANTE, juntar(Fonte.RESTAURANTE, maio, junho), maio) == []


@pytest.mark.parametrize("valor", [None, "sim", 1])
def test_bloqueado_com_outro_tipo_e_erro(valor):
    resposta = ler("restaurante_depois")
    resposta["resumo"]["bloqueado"] = valor
    with pytest.raises(RespostaInesperada, match="bloqueado"):
        restaurante.normalizar(resposta)


def test_auxilio_concedido_avisa_uma_vez_so():
    sem = auxilio.normalizar({"possui_auxilio_alimentacao": False, "participacoes": []})
    com = dados(Fonte.AUXILIO, "antes")
    (evento,) = comparar(Fonte.AUXILIO, sem, com)
    assert evento.payload["mudanca"] == "concedido"
    # Some por um instante e volta: não é auxílio novo
    assert comparar(Fonte.AUXILIO, com, sem) == []
    assert comparar(Fonte.AUXILIO, juntar(Fonte.AUXILIO, com, sem), com) == []


def test_auxilio_que_troca_de_programa_com_as_mesmas_refeicoes_nao_avisa():
    antes, depois = dados(Fonte.AUXILIO, "antes"), dados(Fonte.AUXILIO, "antes")
    depois["participacoes"] = {"8": False}
    assert comparar(Fonte.AUXILIO, antes, depois) == []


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
