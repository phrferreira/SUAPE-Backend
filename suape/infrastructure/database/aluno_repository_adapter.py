from collections.abc import Mapping
from datetime import datetime, time
from typing import Any

from sqlalchemy import case, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.ports.aluno_repository_port import AlunoRepositoryPort, Cadastro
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

    async def salvar_login(self, dados: DadosSuap, tokens: TokensSuap) -> int:
        async with self._fabrica_sessao.begin() as sessao:
            novo = insert(AlunoModelo).values(
                suap_user_id=dados.suap_user_id, nome=dados.nome, email_aviso=dados.email
            )
            aluno_id = await sessao.scalar(
                novo.on_conflict_do_update(
                    index_elements=[AlunoModelo.suap_user_id],
                    set_={
                        "nome": novo.excluded.nome,
                        # O login novo resolve o acesso vencido, mas não desfaz uma pausa
                        "status": case(
                            (
                                AlunoModelo.status == StatusAluno.PRECISA_LOGIN.value,
                                StatusAluno.ATIVO.value,
                            ),
                            else_=AlunoModelo.status,
                        ),
                    },
                ).returning(AlunoModelo.id)
            )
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
        return aluno_id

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
            ),
            # Um tipo de aviso criado depois do cadastro começa ligado
            preferencias={tipo: salvas.get(tipo.value, True) for tipo in TipoAviso},
        )

    async def atualizar(
        self,
        aluno_id: int,
        *,
        email_aviso: str | None = None,
        hora_resumo: time | None = None,
        status: StatusAluno | None = None,
        preferencias: Mapping[TipoAviso, bool] | None = None,
    ) -> None:
        campos = {
            "email_aviso": email_aviso,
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

    async def listar_ativos(self) -> list[int]:
        async with self._fabrica_sessao() as sessao:
            ids = await sessao.scalars(
                select(AlunoModelo.id)
                .where(AlunoModelo.status == StatusAluno.ATIVO.value)
                .order_by(AlunoModelo.id)
            )
            return list(ids)

    async def listar_para_resumo(self, agora: datetime) -> list[int]:
        async with self._fabrica_sessao() as sessao:
            ids = await sessao.scalars(
                select(AlunoModelo.id)
                .where(
                    AlunoModelo.status == StatusAluno.ATIVO.value,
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
