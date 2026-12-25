from collections.abc import Mapping
from datetime import time

from sqlalchemy import case, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from suape.application.ports.aluno_repository_port import AlunoRepositoryPort, Cadastro
from suape.application.ports.cifra_port import CifraPort
from suape.application.ports.suap_auth_port import DadosSuap, TokensSuap
from suape.domain.aluno import Aluno, StatusAluno
from suape.domain.tipo_aviso import TipoAviso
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
            cifrados = {
                "access_token_cifrado": self._cifra.cifrar(tokens.access_token),
                "refresh_token_cifrado": self._cifra.cifrar(tokens.refresh_token),
                "expira_em": tokens.expira_em,
            }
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
