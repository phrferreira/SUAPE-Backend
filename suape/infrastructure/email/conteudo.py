"""Transforma os eventos de um lote no assunto e no corpo do e-mail."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

from jinja2 import Environment, PackageLoader, StrictUndefined

from suape.domain.alerts import auxilio_alimentacao, topico
from suape.domain.evento import PRECISA_LOGIN, Entrega, Evento
from suape.domain.reminders import datas_calendario
from suape.domain.tipo_aviso import TipoAviso

ETAPAS = {
    "etapa_1": "etapa 1",
    "etapa_2": "etapa 2",
    "etapa_3": "etapa 3",
    "etapa_4": "etapa 4",
    "avaliacao_final": "avaliação final",
    "media_final": "média final",
}
# As duas rotas do SUAP usam nomes diferentes para o café
REFEICOES = {
    "cafe": "café da manhã",
    "cafe_da_manha": "café da manhã",
    "almoco": "almoço",
    "jantar": "jantar",
}
MARCOS = {
    **{f"fim_etapa_{n}": f"Fim da etapa {n}" for n in range(1, 5)},
    datas_calendario.INICIO_PROVA_FINAL: "Início da prova final",
    datas_calendario.INICIO_TRANCAMENTO: "Início do trancamento",
    datas_calendario.FIM_TRANCAMENTO: "Fim do trancamento",
}
DIAS = ("seg", "ter", "qua", "qui", "sex")
AUXILIO = {
    auxilio_alimentacao.CONCEDIDO: "O auxílio foi concedido.",
    auxilio_alimentacao.SUSPENSO: "O auxílio foi suspenso.",
    auxilio_alimentacao.REFEICOES: "As refeições do auxílio mudaram.",
}


@dataclass(frozen=True)
class Item:
    titulo: str
    detalhe: str
    link: str
    texto_link: str = "Ver no SUAP"


@dataclass(frozen=True)
class Conteudo:
    assunto: str
    html: str
    texto: str


class MontadorDeEmail:
    def __init__(self, *, suap_url: str, front_url: str, url_login: str) -> None:
        self._suap_url = suap_url.rstrip("/") + "/"
        self._front_url = front_url.rstrip("/") + "/"
        self._url_login = url_login
        ambiente = Environment(
            loader=PackageLoader("suape.infrastructure.email"),
            autoescape=lambda nome: nome is not None and nome.endswith(".html"),
            undefined=StrictUndefined,
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._html = ambiente.get_template("avisos.html")
        self._texto = ambiente.get_template("avisos.txt")
        self._confirmacao_html = ambiente.get_template("confirmacao.html")
        self._confirmacao_texto = ambiente.get_template("confirmacao.txt")

    def montar(self, nome: str, eventos: list[Evento], link_descadastro: str) -> Conteudo:
        itens = [self._item(evento.tipo, evento.payload) for evento in eventos]
        dados = {
            "nome": nome,
            "itens": itens,
            "link_preferencias": self._front_url,
            "link_descadastro": link_descadastro,
        }
        return Conteudo(
            assunto=self._assunto(eventos, itens),
            html=self._html.render(dados),
            texto=self._texto.render(dados),
        )

    def montar_confirmacao(self, link: str) -> Conteudo:
        """Sem o nome do aluno: o endereço digitado pode ser de outra pessoa."""
        return Conteudo(
            assunto="Confirme seu e-mail no SUAPE",
            html=self._confirmacao_html.render(link=link),
            texto=self._confirmacao_texto.render(link=link),
        )

    @staticmethod
    def _assunto(eventos: list[Evento], itens: list[Item]) -> str:
        if any(evento.tipo == PRECISA_LOGIN for evento in eventos):
            return "Entre de novo no SUAPE para continuar recebendo avisos"
        if eventos[0].entrega is Entrega.RESUMO:
            total = "1 lembrete" if len(itens) == 1 else f"{len(itens)} lembretes"
            return f"Seu resumo do dia: {total}"
        # Sem a nota nem as faltas: o assunto aparece na tela bloqueada do celular
        return itens[0].titulo if len(itens) == 1 else f"{len(itens)} novidades no SUAP"

    def _item(self, tipo: str, dados: dict[str, Any]) -> Item:
        disciplina = dados.get("disciplina") or "uma disciplina"
        link = self._link(dados.get("url"))
        match tipo:
            case TipoAviso.NOTA:
                acao = "Nota alterada" if dados["antes"] is not None else "Nota nova"
                antes = f" (antes era {dados['antes']})" if dados["antes"] is not None else ""
                etapa = ETAPAS[dados["etapa"]]
                detalhe = f"{etapa.capitalize()}: {dados['nota']}{antes}."
                return Item(f"{acao} em {disciplina}", detalhe, link)
            case TipoAviso.SITUACAO:
                antes = f" (antes era {dados['antes']})" if dados["antes"] else ""
                detalhe = f"Agora: {dados['situacao']}{antes}."
                return Item(f"Situação mudou em {disciplina}", detalhe, link)
            case TipoAviso.FALTA_DISCIPLINA:
                detalhe = f"Total de faltas: {dados['faltas']} (antes eram {dados['antes']})."
                if dados["frequencia"] is not None:
                    detalhe += f" Frequência: {str(dados['frequencia']).replace('.', ',')}%."
                return Item(f"Falta nova em {disciplina}", detalhe, link)
            case TipoAviso.TRABALHO:
                detalhe = dados["titulo"] or "Sem título"
                if dados["data_limite"]:
                    detalhe += f". Prazo: {_data(dados['data_limite'])}"
                return Item(f"Trabalho novo em {disciplina}", detalhe, link, "Abrir trabalho")
            case TipoAviso.MATERIAL:
                detalhe = dados["descricao"] or "Sem descrição"
                return Item(f"Material novo em {disciplina}", detalhe, link, "Abrir material")
            case TipoAviso.MENSAGEM:
                detalhe = dados["assunto"] or "Sem assunto"
                if dados["remetente"]:
                    detalhe += f". De: {dados['remetente']}"
                return Item("Mensagem nova no SUAP", detalhe, link)
            case TipoAviso.TOPICO:
                resposta = dados["mudanca"] == topico.RESPOSTA
                acao = "Resposta no seu tópico" if resposta else "Tópico novo"
                detalhe = dados["titulo"] or "Sem título"
                if dados["usuario"]:
                    detalhe += f". De: {dados['usuario']}"
                return Item(f"{acao} em {disciplina}", detalhe, link)
            case TipoAviso.AVALIACAO:
                detalhe = f"{dados['nome'] or 'Sem descrição'}. Data: {_data(dados['data'])}."
                if dados["diario"]:
                    detalhe += f" Diário: {dados['diario'].rstrip('.')}."
                if dados["peso"] is not None:
                    detalhe += f" Peso: {dados['peso']}."
                return Item("Avaliação marcada", detalhe, link)
            case TipoAviso.FALTA_RESTAURANTE:
                detalhe = f"{_refeicao(dados['refeicao']).capitalize()} de {_data(dados['data'])}."
                if dados["strikes_restantes"] is not None:
                    detalhe += f" Faltas restantes antes do bloqueio: {dados['strikes_restantes']}."
                return Item("Falta no restaurante", detalhe, link)
            case TipoAviso.BLOQUEIO_RESTAURANTE:
                detalhe = "Seu acesso ao restaurante está bloqueado."
                if dados["motivo"]:
                    detalhe += f" Motivo: {dados['motivo'].rstrip('.')}."
                if dados["desbloqueio"]:
                    detalhe += f" Previsão de desbloqueio: {_data(dados['desbloqueio'])}."
                return Item("Bloqueio no restaurante", detalhe, link)
            case TipoAviso.JUSTIFICATIVA:
                detalhe = (
                    f"{_refeicao(dados['refeicao']).capitalize()} de {_data(dados['data'])}. "
                    f"Agora: {dados['status']} (antes era {dados['antes']})."
                )
                return Item("Justificativa de falta atualizada", detalhe, link)
            case TipoAviso.AUXILIO_ALIMENTACAO:
                detalhe = AUXILIO[dados["mudanca"]]
                if dados["refeicoes"]:
                    refeicoes = [_refeicao(r) + _dias(d) for r, d in dados["refeicoes"].items()]
                    detalhe += f" Refeições: {', '.join(sorted(refeicoes))}."
                return Item("Mudança no auxílio alimentação", detalhe, link)
            case TipoAviso.PRAZO_TRABALHO:
                detalhe = f"{dados['titulo'] or 'Sem título'}. Prazo: {_quando(dados)}."
                return Item(f"Prazo de trabalho em {disciplina}", detalhe, link, "Abrir trabalho")
            case TipoAviso.AVALIACAO_CHEGANDO:
                detalhe = f"{dados['nome'] or 'Sem descrição'}. Data: {_quando(dados)}."
                if dados["diario"]:
                    detalhe += f" Diário: {dados['diario'].rstrip('.')}."
                return Item("Avaliação chegando", detalhe, link)
            case TipoAviso.FREQUENCIA_BAIXA:
                onde = f"em {dados['disciplina']}" if dados["disciplina"] else "no período"
                frequencia = f"{dados['frequencia']:g}".replace(".", ",")
                detalhe = f"Agora: {frequencia}%, abaixo de {dados['limite']}%."
                return Item(f"Frequência baixa {onde}", detalhe, link)
            case TipoAviso.DATAS_CALENDARIO:
                titulo = MARCOS[dados["marco"]]
                return Item(titulo, f"{_quando(dados).capitalize()}.", link)
            case "precisa_login":
                detalhe = (
                    "Seu acesso ao SUAP venceu e os avisos estão parados até você entrar de novo."
                )
                return Item("Entre de novo no SUAPE", detalhe, self._url_login, "Entrar com o SUAP")
        raise ValueError(f"Aviso sem texto de e-mail: {tipo}")

    def _link(self, url: str | None) -> str:
        """O endereço vem do SUAP e pode ser relativo; só http(s) vira link."""
        try:
            completo = urljoin(self._suap_url, url or "")
            seguro = urlsplit(completo).scheme in ("http", "https")
        except ValueError:
            seguro = False
        return completo if seguro else self._suap_url


def _refeicao(valor: str) -> str:
    return REFEICOES.get(valor, valor.replace("_", " "))


def _dias(dias: list[str]) -> str:
    # O formato não é documentado: um código como "2" confundiria mais do que ajudaria
    if not dias or any(len(dia) < 3 or not dia[0].isalpha() for dia in dias):
        return ""
    ordem = {inicio: posicao for posicao, inicio in enumerate(DIAS)}
    em_ordem = sorted(dias, key=lambda dia: ordem.get(dia[:3].lower(), len(DIAS)))
    return f" ({', '.join(dia.replace('_', ' ') for dia in em_ordem)})"


def _quando(dados: dict[str, Any]) -> str:
    # O resumo só sai no dia em que foi montado, então "hoje" e "amanhã" continuam certos
    dias = dados["dias"]
    relativo = {0: "hoje", 1: "amanhã"}.get(dias, f"em {dias} dias")
    return f"{relativo}, {_data(dados['data'])}"


def _data(valor: str) -> str:
    try:
        data = datetime.fromisoformat(valor)
    except ValueError:
        return valor
    return f"{data:%d/%m/%Y}" if len(valor) <= 10 else f"{data:%d/%m/%Y às %H:%M}"
