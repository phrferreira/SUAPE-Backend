from collections.abc import Mapping
from datetime import datetime, time
from typing import Any

from sqlalchemy import case, delete, literal_column, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.erros import AlunoNaoEncontrado, PedidoRecente
from suape.application.ports.aluno_repository_port import (
    AlunoRepositoryPort,
    Cadastro,
    LoginSalvo,
)
from suape.application.ports.cifra_port import CifraPort
from suape.application.ports.suap_auth_port import DadosSuap, TokensSuap
from suape.domain.aluno import Aluno, StatusAluno
from suape.domain.evento import Evento
from suape.domain.tipo_aviso import TipoAviso
from suape.infrastructure.database.evento_repository_adapter import inserir_eventos
from suape.infrastructure.database.modelos import AlunoModelo, PreferenciaModelo, TokenModelo


class AlunoRepositoryAdapter(AlunoRepositoryPort):
    def __init__(self, fabrica_sessao: async_sessionmaker[AsyncSession], cifra: CifraPort) -> None:
        self._fabrica_sessao = fabrica_sessao
        self._cifra = cifra

    async def termo_aceito(self, suap_user_id: str) -> str | None:
        async with self._fabrica_sessao() as sessao:
            return await sessao.scalar(
                select(AlunoModelo.termo_versao).where(AlunoModelo.suap_user_id == suap_user_id)
            )

    async def salvar_login(
        self, dados: DadosSuap, tokens: TokensSuap, termo_versao: str, agora: datetime
    ) -> LoginSalvo:
        async with self._fabrica_sessao.begin() as sessao:
            novo = insert(AlunoModelo).values(
                suap_user_id=dados.suap_user_id,
                nome=dados.nome,
                email_aviso=dados.email,
                termo_versao=termo_versao,
                termo_aceito_em=agora,
            )
            resultado = await sessao.execute(
                novo.on_conflict_do_update(
                    index_elements=[AlunoModelo.suap_user_id],
                    set_={
                        "nome": novo.excluded.nome,
                        "termo_versao": novo.excluded.termo_versao,
                        "termo_aceito_em": case(
                            (
                                AlunoModelo.termo_versao == novo.excluded.termo_versao,
                                AlunoModelo.termo_aceito_em,
                            ),
                            else_=novo.excluded.termo_aceito_em,
                        ),
                        # O login novo resolve o acesso vencido, mas não desfaz uma pausa
                        "status": case(
                            (
                                AlunoModelo.status == StatusAluno.PRECISA_LOGIN.value,
                                StatusAluno.ATIVO.value,
                            ),
                            else_=AlunoModelo.status,
                        ),
                    },
                ).returning(
                    AlunoModelo.id,
                    # No Postgres, xmax só é zero na linha recém-criada, não na atualizada
                    literal_column("alunos.xmax = 0").label("conta_nova"),
                )
            )
            aluno_id, conta_nova = resultado.one()
            cifrados = self._cifrar(tokens)
            await sessao.execute(
                insert(TokenModelo)
                .values(aluno_id=aluno_id, **cifrados)
                .on_conflict_do_update(index_elements=[TokenModelo.aluno_id], set_=cifrados)
            )
            await sessao.execute(
                insert(PreferenciaModelo)
                .values([{"aluno_id": aluno_id, "tipo_aviso": t.value} for t in TipoAviso])
                .on_conflict_do_nothing()
            )
        return LoginSalvo(aluno_id, conta_nova)

    async def obter(self, aluno_id: int) -> Cadastro | None:
        async with self._fabrica_sessao() as sessao:
            modelo = await sessao.get(AlunoModelo, aluno_id)
            if modelo is None:
                return None
            linhas = await sessao.execute(
                select(PreferenciaModelo.tipo_aviso, PreferenciaModelo.ativo).where(
                    PreferenciaModelo.aluno_id == aluno_id
                )
            )
            salvas = {tipo: ativo for tipo, ativo in linhas}
        return Cadastro(
            aluno=Aluno(
                id=modelo.id,
                nome=modelo.nome,
                email_aviso=modelo.email_aviso,
                status=StatusAluno(modelo.status),
                hora_resumo=modelo.hora_resumo,
                email_pendente=modelo.email_pendente,
                termo_versao=modelo.termo_versao,
            ),
            # Um tipo de aviso criado depois do cadastro começa ligado
            preferencias={tipo: salvas.get(tipo.value, True) for tipo in TipoAviso},
        )

    async def atualizar(
        self,
        aluno_id: int,
        *,
        hora_resumo: time | None = None,
        status: StatusAluno | None = None,
        preferencias: Mapping[TipoAviso, bool] | None = None,
    ) -> None:
        campos = {
            "hora_resumo": hora_resumo,
            "status": status.value if status else None,
        }
        campos = {nome: valor for nome, valor in campos.items() if valor is not None}
        async with self._fabrica_sessao.begin() as sessao:
            if campos:
                await sessao.execute(
                    update(AlunoModelo).where(AlunoModelo.id == aluno_id).values(**campos)
                )
            if preferencias:
                novas = insert(PreferenciaModelo).values(
                    [
                        {"aluno_id": aluno_id, "tipo_aviso": tipo.value, "ativo": ativo}
                        for tipo, ativo in preferencias.items()
                    ]
                )
                await sessao.execute(
                    novas.on_conflict_do_update(
                        index_elements=[PreferenciaModelo.aluno_id, PreferenciaModelo.tipo_aviso],
                        set_={"ativo": novas.excluded.ativo},
                    )
                )

    async def guardar_email_pendente(
        self, aluno_id: int, email: str, agora: datetime, limite: datetime
    ) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            # A condição fica no UPDATE para dois pedidos juntos não mandarem dois e-mails
            guardado = await sessao.scalar(
                update(AlunoModelo)
                .where(
                    AlunoModelo.id == aluno_id,
                    or_(
                        AlunoModelo.email_pedido_em.is_(None),
                        AlunoModelo.email_pedido_em <= limite,
                    ),
                )
                .values(email_pendente=email, email_pedido_em=agora)
                .returning(AlunoModelo.id)
            )
            if guardado is not None:
                return
            if await sessao.get(AlunoModelo, aluno_id) is None:
                raise AlunoNaoEncontrado
            raise PedidoRecente

    async def descartar_email_pendente(self, aluno_id: int, email: str) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(
                update(AlunoModelo)
                .where(AlunoModelo.id == aluno_id, AlunoModelo.email_pendente == email)
                .values(email_pendente=None, email_pedido_em=None)
            )

    async def confirmar_email(self, aluno_id: int, email: str) -> bool:
        async with self._fabrica_sessao.begin() as sessao:
            confirmado = await sessao.scalar(
                update(AlunoModelo)
                .where(AlunoModelo.id == aluno_id, AlunoModelo.email_pendente == email)
                .values(email_aviso=email, email_pendente=None)
                .returning(AlunoModelo.id)
            )
        return confirmado is not None

    async def apagar(self, aluno_id: int) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            # As outras tabelas do aluno vão junto (ON DELETE CASCADE)
            await sessao.execute(delete(AlunoModelo).where(AlunoModelo.id == aluno_id))

    async def listar_ativos(self) -> list[int]:
        async with self._fabrica_sessao() as sessao:
            ids = await sessao.scalars(
                select(AlunoModelo.id)
                .where(
                    AlunoModelo.status == StatusAluno.ATIVO.value,
                    AlunoModelo.termo_versao.is_not(None),
                )
                .order_by(AlunoModelo.id)
            )
            return list(ids)

    async def listar_para_resumo(self, agora: datetime) -> list[int]:
        async with self._fabrica_sessao() as sessao:
            ids = await sessao.scalars(
                select(AlunoModelo.id)
                .where(
                    AlunoModelo.status == StatusAluno.ATIVO.value,
                    AlunoModelo.termo_versao.is_not(None),
                    AlunoModelo.email_aviso.is_not(None),
                    AlunoModelo.hora_resumo <= agora.time(),
                    or_(
                        AlunoModelo.ultimo_resumo.is_(None),
                        AlunoModelo.ultimo_resumo < agora.date(),
                    ),
                )
                .order_by(AlunoModelo.id)
            )
            return list(ids)

    async def obter_tokens(self, aluno_id: int) -> TokensSuap | None:
        async with self._fabrica_sessao() as sessao:
            modelo = await sessao.get(TokenModelo, aluno_id)
        if modelo is None:
            return None
        return TokensSuap(
            access_token=self._cifra.decifrar(modelo.access_token_cifrado),
            refresh_token=self._cifra.decifrar(modelo.refresh_token_cifrado),
            expira_em=modelo.expira_em,
        )

    async def trocar_tokens(self, aluno_id: int, antigos: TokensSuap, novos: TokensSuap) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            await sessao.execute(
                update(TokenModelo)
                .where(TokenModelo.aluno_id == aluno_id, TokenModelo.expira_em == antigos.expira_em)
                .values(**self._cifrar(novos))
            )

    async def pedir_novo_login(self, aluno_id: int, recusados: TokensSuap, evento: Evento) -> None:
        async with self._fabrica_sessao.begin() as sessao:
            # Trava os tokens: um login feito agora mesmo não pode ser desfeito
            ainda_valem = await sessao.scalar(
                select(TokenModelo.aluno_id)
                .where(
                    TokenModelo.aluno_id == aluno_id, TokenModelo.expira_em == recusados.expira_em
                )
                .with_for_update()
            )
            if ainda_valem is None:
                return
            await sessao.execute(
                update(AlunoModelo)
                .where(AlunoModelo.id == aluno_id, AlunoModelo.status == StatusAluno.ATIVO.value)
                .values(status=StatusAluno.PRECISA_LOGIN.value)
            )
            await inserir_eventos(sessao, aluno_id, [evento])

    def _cifrar(self, tokens: TokensSuap) -> dict[str, Any]:
        return {
            "access_token_cifrado": self._cifra.cifrar(tokens.access_token),
            "refresh_token_cifrado": self._cifra.cifrar(tokens.refresh_token),
            "expira_em": tokens.expira_em,
        }
