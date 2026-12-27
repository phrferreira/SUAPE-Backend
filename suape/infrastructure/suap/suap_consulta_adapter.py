import asyncio
from datetime import UTC, datetime
from typing import Any

import httpx

from suape.application.erros import (
    RespostaInesperada,
    RotaNegada,
    SuapIndisponivel,
    SuapLimitou,
    TokenVencido,
)
from suape.application.ports.suap_consulta_port import SuapConsultaPort
from suape.domain.fonte import Fonte
from suape.infrastructure.suap.sources import (
    auxilio,
    avaliacoes,
    boletim,
    calendario,
    diarios,
    frequencia,
    justificativas,
    materiais,
    mensagens,
    restaurante,
    topicos,
    trabalhos,
)

FONTES = {
    Fonte.BOLETIM: boletim,
    Fonte.TRABALHOS: trabalhos,
    Fonte.MATERIAIS: materiais,
    Fonte.TOPICOS: topicos,
    Fonte.MENSAGENS: mensagens,
    Fonte.AVALIACOES: avaliacoes,
    Fonte.JUSTIFICATIVAS: justificativas,
}
# Respondem um objeto só, sem páginas
FONTES_DE_OBJETO = {
    Fonte.RESTAURANTE: restaurante,
    Fonte.AUXILIO: auxilio,
    Fonte.FREQUENCIA: frequencia,
    Fonte.CALENDARIO: calendario,
}
MAXIMO_DE_PAGINAS = 50
PERIODOS_VERIFICADOS = 4


class SuapConsultaAdapter(SuapConsultaPort):
    """Só faz GET. As respostas têm dados do aluno: nunca coloque o corpo em log ou exceção."""

    def __init__(self, http: httpx.AsyncClient, *, pausa: float) -> None:
        self._http = http
        self._pausa = pausa

    async def consultar(self, fonte: Fonte, chave: str, access_token: str) -> dict[str, Any]:
        if fonte is Fonte.DIARIOS:
            return await self._diarios(access_token)
        if fonte in FONTES_DE_OBJETO:
            modulo = FONTES_DE_OBJETO[fonte]
            resposta = await self._pedir(modulo.caminho(chave), {}, access_token)
            # null: rota liberada, sem dados
            return modulo.normalizar(resposta) if resposta is not None else {}
        modulo = FONTES[fonte]
        filtros = (
            justificativas.parametros(datetime.now(UTC).date())
            if fonte is Fonte.JUSTIFICATIVAS
            else {}
        )
        itens = await self._listar(modulo.caminho(chave), access_token, filtros)
        return modulo.normalizar(itens)

    async def _diarios(self, access_token: str) -> dict[str, Any]:
        """O período mais recente que já tem diários: o SUAP lista antes os que nem começaram."""
        itens = await self._listar(diarios.CAMINHO_PERIODOS, access_token)
        for periodo in diarios.normalizar_periodos(itens)[:PERIODOS_VERIFICADOS]:
            encontrados = diarios.normalizar(
                await self._listar(diarios.caminho(periodo), access_token)
            )
            if encontrados:
                return {"periodo": periodo, "diarios": encontrados}
        return {"periodo": None, "diarios": {}}

    async def _listar(
        self, caminho: str, access_token: str, filtros: dict[str, str] | None = None
    ) -> list[Any]:
        itens: list[Any] = []
        # Conta as páginas em vez de seguir `next`, para o token nunca ir a outro endereço
        for pagina in range(1, MAXIMO_DE_PAGINAS + 1):
            dados = await self._pedir(caminho, {**(filtros or {}), "page": pagina}, access_token)
            if dados is None:  # null: rota liberada, sem dados
                return itens
            if not isinstance(dados, dict) or not isinstance(dados.get("results"), list):
                raise RespostaInesperada("a resposta não é uma lista paginada")
            itens += dados["results"]
            if not dados.get("next"):
                return itens
        raise RespostaInesperada("páginas demais")

    async def _pedir(self, caminho: str, parametros: dict[str, Any], access_token: str) -> Any:
        await asyncio.sleep(self._pausa)
        try:
            resposta = await self._http.get(
                caminho,
                params=parametros,
                headers={"Authorization": f"Bearer {access_token}"},
            )
        except httpx.HTTPError as erro:
            raise SuapIndisponivel(type(erro).__name__) from None
        status = resposta.status_code
        if status == 401:
            raise TokenVencido
        if status in (403, 404):
            raise RotaNegada(f"HTTP {status}")
        if status in (400, 422):
            # Filtro recusado não é queda: insistir ou pausar os outros alunos não resolve
            raise RespostaInesperada(f"HTTP {status}")
        if status == 429:
            raise SuapLimitou("HTTP 429")
        if status != 200:
            raise SuapIndisponivel(f"HTTP {status}")
        try:
            return resposta.json()
        except ValueError:
            raise SuapIndisponivel("a resposta não é JSON") from None
