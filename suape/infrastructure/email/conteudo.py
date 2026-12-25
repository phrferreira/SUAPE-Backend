"""Transforma os eventos de um lote no assunto e no corpo do e-mail."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

from jinja2 import Environment, PackageLoader, StrictUndefined

from suape.domain.evento import PRECISA_LOGIN, Evento
from suape.domain.tipo_aviso import TipoAviso

ETAPAS = {
    "etapa_1": "etapa 1",
    "etapa_2": "etapa 2",
    "etapa_3": "etapa 3",
    "etapa_4": "etapa 4",
    "avaliacao_final": "avaliação final",
    "media_final": "média final",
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

    def montar(self, nome: str, eventos: list[Evento]) -> Conteudo:
        itens = [self._item(evento.tipo, evento.payload) for evento in eventos]
        dados = {"nome": nome, "itens": itens, "link_preferencias": self._front_url}
        return Conteudo(
            assunto=self._assunto(eventos, itens),
            html=self._html.render(dados),
            texto=self._texto.render(dados),
        )

    @staticmethod
    def _assunto(eventos: list[Evento], itens: list[Item]) -> str:
        if any(evento.tipo == PRECISA_LOGIN for evento in eventos):
            return "Entre de novo no SUAPE para continuar recebendo avisos"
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


def _data(valor: str) -> str:
    try:
        data = datetime.fromisoformat(valor)
    except ValueError:
        return valor
    return f"{data:%d/%m/%Y}" if len(valor) <= 10 else f"{data:%d/%m/%Y às %H:%M}"
