from fastapi import APIRouter, HTTPException

from suape.presentation.api.dependencias import VerificarSaudeDep, VerificarWorkerDep

router = APIRouter(tags=["saúde"])


@router.get("/health")
@router.head("/health", include_in_schema=False)
async def saude(verificar_saude: VerificarSaudeDep) -> dict[str, str]:
    if not await verificar_saude.executar():
        raise HTTPException(status_code=503, detail="Banco indisponível")
    return {"status": "ok"}


@router.get("/health/worker")
async def saude_do_worker(verificar_worker: VerificarWorkerDep) -> dict[str, str]:
    """Separada do /health para um worker parado não fazer a hospedagem reiniciar a API."""
    if not await verificar_worker.executar():
        raise HTTPException(status_code=503, detail="O worker não terminou um ciclo no prazo")
    return {"status": "ok"}
