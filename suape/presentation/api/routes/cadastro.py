from datetime import time
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr

from suape.application.erros import AlunoNaoEncontrado, PrecisaEntrarDeNovo
from suape.application.ports.aluno_repository_port import Cadastro
from suape.domain.aluno import StatusAluno
from suape.domain.tipo_aviso import GrupoAviso, TipoAviso
from suape.presentation.api.dependencias import (
    AlunoIdDep,
    AtualizarCadastroDep,
    ObterCadastroDep,
)

router = APIRouter(prefix="/me", tags=["cadastro"])


def sem_fuso(hora: time) -> time:
    if hora.tzinfo is not None:
        raise ValueError("Informe a hora local, sem fuso")
    return hora


class PreferenciaResposta(BaseModel):
    tipo: TipoAviso
    grupo: GrupoAviso
    ativo: bool


class CadastroResposta(BaseModel):
    nome: str
    email_aviso: str | None
    status: StatusAluno
    hora_resumo: time
    preferencias: list[PreferenciaResposta]

    @classmethod
    def de(cls, cadastro: Cadastro) -> Self:
        return cls(
            nome=cadastro.aluno.nome,
            email_aviso=cadastro.aluno.email_aviso,
            status=cadastro.aluno.status,
            hora_resumo=cadastro.aluno.hora_resumo,
            preferencias=[
                PreferenciaResposta(tipo=tipo, grupo=tipo.grupo, ativo=ativo)
                for tipo, ativo in cadastro.preferencias.items()
            ],
        )


class CadastroAlteracao(BaseModel):
    """Só os campos enviados mudam."""

    model_config = ConfigDict(extra="forbid")

    email_aviso: EmailStr | None = None
    hora_resumo: Annotated[time, AfterValidator(sem_fuso)] | None = None
    pausado: bool | None = None
    preferencias: dict[TipoAviso, bool] | None = None


@router.get("")
async def ver_cadastro(
    aluno_id: AlunoIdDep, obter_cadastro: ObterCadastroDep, resposta: Response
) -> CadastroResposta:
    resposta.headers["Cache-Control"] = "no-store"
    try:
        return CadastroResposta.de(await obter_cadastro.executar(aluno_id))
    except AlunoNaoEncontrado:
        raise HTTPException(status_code=401, detail="Entre com o SUAP") from None


@router.patch("")
async def alterar_cadastro(
    aluno_id: AlunoIdDep, atualizar_cadastro: AtualizarCadastroDep, mudancas: CadastroAlteracao
) -> CadastroResposta:
    try:
        cadastro = await atualizar_cadastro.executar(
            aluno_id,
            email_aviso=mudancas.email_aviso,
            hora_resumo=mudancas.hora_resumo,
            pausado=mudancas.pausado,
            preferencias=mudancas.preferencias,
        )
    except AlunoNaoEncontrado:
        raise HTTPException(status_code=401, detail="Entre com o SUAP") from None
    except PrecisaEntrarDeNovo:
        raise HTTPException(
            status_code=409, detail="Entre com o SUAP de novo para reativar os avisos"
        ) from None
    return CadastroResposta.de(cadastro)
