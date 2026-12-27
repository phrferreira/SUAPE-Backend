import logging
from datetime import time
from typing import Annotated, Self

from fastapi import APIRouter, HTTPException, Response
from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr

from suape.application.erros import (
    AlunoNaoEncontrado,
    EnvioNaoConfigurado,
    FalhaNoEnvio,
    PedidoRecente,
    PrecisaEntrarDeNovo,
)
from suape.application.ports.aluno_repository_port import Cadastro
from suape.domain import termo
from suape.domain.aluno import StatusAluno
from suape.domain.tipo_aviso import GrupoAviso, TipoAviso
from suape.presentation.api.dependencias import (
    AlunoIdDep,
    ApagarContaDep,
    AtualizarCadastroDep,
    CookieSessaoDep,
    ObterCadastroDep,
    PedirTrocaDeEmailDep,
)

log = logging.getLogger(__name__)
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
    email_pendente: str | None
    status: StatusAluno
    hora_resumo: time
    termo_pendente: bool
    preferencias: list[PreferenciaResposta]

    @classmethod
    def de(cls, cadastro: Cadastro) -> Self:
        return cls(
            nome=cadastro.aluno.nome,
            email_aviso=cadastro.aluno.email_aviso,
            email_pendente=cadastro.aluno.email_pendente,
            status=cadastro.aluno.status,
            hora_resumo=cadastro.aluno.hora_resumo,
            termo_pendente=cadastro.aluno.termo_versao != termo.VERSAO,
            preferencias=[
                PreferenciaResposta(tipo=tipo, grupo=tipo.grupo, ativo=ativo)
                for tipo, ativo in cadastro.preferencias.items()
            ],
        )


class CadastroAlteracao(BaseModel):
    """Só os campos enviados mudam."""

    model_config = ConfigDict(extra="forbid")

    hora_resumo: Annotated[time, AfterValidator(sem_fuso)] | None = None
    pausado: bool | None = None
    preferencias: dict[TipoAviso, bool] | None = None


class EmailNovo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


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


@router.post("/email", status_code=202)
async def trocar_email(
    aluno_id: AlunoIdDep, pedir_troca_de_email: PedirTrocaDeEmailDep, novo: EmailNovo
) -> CadastroResposta:
    """Manda um link ao endereço novo; os avisos só mudam para ele depois do clique."""
    try:
        return CadastroResposta.de(await pedir_troca_de_email.executar(aluno_id, novo.email))
    except AlunoNaoEncontrado:
        raise HTTPException(status_code=401, detail="Entre com o SUAP") from None
    except PedidoRecente:
        raise HTTPException(
            status_code=429, detail="Espere alguns minutos para pedir outra troca de e-mail"
        ) from None
    except EnvioNaoConfigurado:
        raise HTTPException(status_code=503, detail="Envio de e-mail não configurado") from None
    except FalhaNoEnvio as erro:
        log.error("Confirmação de e-mail do aluno %s não enviada: %s", aluno_id, erro)
        raise HTTPException(
            status_code=502, detail="Não foi possível enviar o e-mail de confirmação"
        ) from None


@router.delete("", status_code=204)
async def apagar_cadastro(
    aluno_id: AlunoIdDep,
    apagar_conta: ApagarContaDep,
    cookie_sessao: CookieSessaoDep,
    resposta: Response,
) -> None:
    """Apaga a conta e todos os dados do aluno. Não dá para desfazer."""
    await apagar_conta.executar(aluno_id)
    cookie_sessao.apagar(resposta)
