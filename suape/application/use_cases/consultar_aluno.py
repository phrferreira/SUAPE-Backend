import logging
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from typing import Any

from suape.application.erros import (
    LoginRecusado,
    RespostaInesperada,
    RotaNegada,
    SuapIndisponivel,
    SuapLimitou,
    TokenVencido,
)
from suape.application.ports.aluno_repository_port import AlunoRepositoryPort
from suape.application.ports.ciclo_repository_port import ResumoCiclo
from suape.application.ports.snapshot_repository_port import SnapshotRepositoryPort
from suape.application.ports.suap_auth_port import SuapAuthPort, TokensSuap
from suape.application.ports.suap_consulta_port import SuapConsultaPort
from suape.domain.alerts.registro import FONTES_DE_AVISOS, fontes_dos_avisos, gerar_eventos
from suape.domain.diarios import atualizar_diarios, periodos_do_boletim
from suape.domain.evento import PRECISA_LOGIN, Evento
from suape.domain.fonte import Fonte
from suape.domain.reminders.registro import FONTES_DE_LEMBRETES, fontes_dos_lembretes
from suape.domain.snapshot import CHAVE_UNICA_DA_FONTE, Fotos, Snapshot, juntar

log = logging.getLogger(__name__)

MARGEM_DO_TOKEN = timedelta(minutes=30)
# Um ciclo começa alguns instantes antes ou depois do anterior: sem a folga, uma consulta
# de 30 minutos ficaria para o ciclo seguinte e aconteceria só de hora em hora
FOLGA = timedelta(minutes=1)
ESPERA_ROTA_NEGADA = timedelta(days=1)
QUEDAS_SEGUIDAS = 3
# Uma consulta por aluno; as outras dependem do período e dos diários
FONTES_AVULSAS = (
    Fonte.MENSAGENS,
    Fonte.AVALIACOES,
    Fonte.RESTAURANTE,
    Fonte.JUSTIFICATIVAS,
    Fonte.AUXILIO,
)


class SuapForaDoAr(Exception):
    """Falhas seguidas demais: melhor parar o ciclo do que insistir."""


class _Acesso:
    """Tokens do aluno durante o ciclo."""

    def __init__(self, aluno_id: int, tokens: TokensSuap) -> None:
        self.aluno_id = aluno_id
        self.tokens = tokens
        self.renovado = False


class ConsultarAluno:
    """Busca o que está na hora, compara com a última foto e guarda os eventos."""

    def __init__(
        self,
        alunos: AlunoRepositoryPort,
        snapshots: SnapshotRepositoryPort,
        suap_auth: SuapAuthPort,
        suap: SuapConsultaPort,
        agora: Callable[[], datetime],
    ) -> None:
        self._alunos = alunos
        self._snapshots = snapshots
        self._suap_auth = suap_auth
        self._suap = suap
        self._agora = agora
        self._quedas = 0

    async def executar(self, aluno_id: int, ciclo: ResumoCiclo) -> None:
        cadastro = await self._alunos.obter(aluno_id)
        tokens = await self._alunos.obter_tokens(aluno_id)
        if cadastro is None or tokens is None:
            return
        ligados = {tipo for tipo, ativo in cadastro.preferencias.items() if ativo}
        acesso = _Acesso(aluno_id, tokens)
        try:
            if tokens.expira_em <= self._agora() + MARGEM_DO_TOKEN:
                await self._renovar(acesso)
            await self._consultar_fontes(acesso, ligados, ciclo)
        except LoginRecusado:
            log.warning("Aluno %s precisa entrar de novo", aluno_id)
            recusados = acesso.tokens
            chave = f"{PRECISA_LOGIN}:{recusados.expira_em.isoformat()}"
            await self._alunos.pedir_novo_login(aluno_id, recusados, Evento(PRECISA_LOGIN, chave))
        except SuapIndisponivel as erro:
            log.warning("Aluno %s: token não renovado (%s)", aluno_id, erro)
            self._contar_queda(erro, ciclo)

    async def _consultar_fontes(self, acesso: _Acesso, ligados: set, ciclo: ResumoCiclo) -> None:
        fotos = await self._snapshots.obter(acesso.aluno_id)
        fontes = fontes_dos_avisos(ligados) | fontes_dos_lembretes(ligados)

        # Sem a foto velha, religar o aviso começa do zero em vez de avisar tudo o que passou
        desligadas = (FONTES_DE_AVISOS | FONTES_DE_LEMBRETES) - fontes
        if any(fonte in desligadas for fonte, _ in fotos):
            await self._snapshots.apagar(acesso.aluno_id, desligadas)

        unica: Mapping[str, dict[str, Any]] = {CHAVE_UNICA_DA_FONTE: {}}
        for fonte in FONTES_AVULSAS:
            if fonte in fontes:
                await self._consultar(acesso, fonte, unica, fotos, ligados, ciclo)
        if fontes.issubset(FONTES_AVULSAS):
            return

        await self._consultar(acesso, Fonte.DIARIOS, unica, fotos, ligados, ciclo)
        foto = fotos.get((Fonte.DIARIOS, CHAVE_UNICA_DA_FONTE))
        if foto is None or foto.dados is None:
            return
        if Fonte.BOLETIM in fontes:
            periodos = {p: {} for p in periodos_do_boletim(foto.dados, self._agora())}
            await self._consultar(acesso, Fonte.BOLETIM, periodos, fotos, ligados, ciclo)
        if foto.dados["periodo"]:
            atual = {foto.dados["periodo"]: {}}
            for fonte in (Fonte.FREQUENCIA, Fonte.CALENDARIO):
                if fonte in fontes:
                    await self._consultar(acesso, fonte, atual, fotos, ligados, ciclo)
        diarios = {id_: {"disciplina": nome} for id_, nome in foto.dados["diarios"].items()}
        for fonte in (Fonte.TRABALHOS, Fonte.MATERIAIS, Fonte.TOPICOS):
            if fonte in fontes:
                await self._consultar(acesso, fonte, diarios, fotos, ligados, ciclo)

    async def _consultar(
        self,
        acesso: _Acesso,
        fonte: Fonte,
        chaves: Mapping[str, dict[str, Any]],
        fotos: Fotos,
        ligados: set,
        ciclo: ResumoCiclo,
    ) -> None:
        """Consulta as chaves da fonte que estão na hora. `chaves` traz o contexto de cada uma."""
        for chave, contexto in chaves.items():
            anterior = fotos.get((fonte, chave))
            if anterior and anterior.proxima_consulta > ciclo.iniciado_em:
                continue
            ciclo.consultas += 1
            try:
                dados = await self._buscar(acesso, fonte, chave)
            except RotaNegada as erro:
                self._quedas = 0
                ciclo.falhas += 1
                log.error("Aluno %s: %s negada (%s)", acesso.aluno_id, fonte, erro)
                ate = ciclo.iniciado_em + ESPERA_ROTA_NEGADA - FOLGA
                await self._snapshots.adiar(acesso.aluno_id, fonte, chave, ate)
                continue
            except RespostaInesperada as erro:
                self._quedas = 0
                ciclo.falhas += 1
                log.error("O SUAP mudou o formato de %s: %s", fonte, erro)
                return
            except SuapIndisponivel as erro:
                log.warning("Aluno %s: %s indisponível (%s)", acesso.aluno_id, fonte, erro)
                self._contar_queda(erro, ciclo)
                return  # as outras chaves da mesma fonte ficam para o próximo ciclo
            self._quedas = 0
            nova = await self._guardar(
                acesso.aluno_id, fonte, chave, anterior, dados, contexto, ligados, ciclo
            )
            if nova is not None:
                fotos[(fonte, chave)] = nova

    async def _guardar(
        self,
        aluno_id: int,
        fonte: Fonte,
        chave: str,
        anterior: Snapshot | None,
        dados: dict[str, Any],
        contexto: dict[str, Any],
        ligados: set,
        ciclo: ResumoCiclo,
    ) -> Snapshot | None:
        agora = self._agora()
        eventos = gerar_eventos(anterior, dados, ligados, contexto)
        antigos = anterior.dados if anterior else None
        if fonte is Fonte.DIARIOS:
            dados = atualizar_diarios(antigos, dados, agora)
        elif antigos is not None:
            dados = juntar(fonte, antigos, dados)
        proxima = ciclo.iniciado_em + fonte.intervalo - FOLGA
        nova = Snapshot(fonte, chave, dados, agora, proxima)
        if not await self._snapshots.salvar(aluno_id, anterior, nova, eventos):
            log.warning("Aluno %s: outra execução já consultou %s", aluno_id, fonte)
            return None
        ciclo.eventos += len(eventos)
        return nova

    async def _buscar(self, acesso: _Acesso, fonte: Fonte, chave: str) -> dict[str, Any]:
        try:
            return await self._suap.consultar(fonte, chave, acesso.tokens.access_token)
        except TokenVencido:
            if acesso.renovado:
                raise RotaNegada("HTTP 401 com token novo") from None
        await self._renovar(acesso)
        try:
            return await self._suap.consultar(fonte, chave, acesso.tokens.access_token)
        except TokenVencido:
            raise RotaNegada("HTTP 401 com token novo") from None

    async def _renovar(self, acesso: _Acesso) -> None:
        novos = await self._suap_auth.renovar(acesso.tokens.refresh_token)
        # O refresh token antigo deixou de valer: grava antes de qualquer outra coisa
        await self._alunos.trocar_tokens(acesso.aluno_id, acesso.tokens, novos)
        acesso.tokens = novos
        acesso.renovado = True

    def _contar_queda(self, erro: SuapIndisponivel, ciclo: ResumoCiclo) -> None:
        ciclo.falhas += 1
        self._quedas += 1
        if isinstance(erro, SuapLimitou) or self._quedas >= QUEDAS_SEGUIDAS:
            self._quedas = 0
            raise SuapForaDoAr(str(erro))
