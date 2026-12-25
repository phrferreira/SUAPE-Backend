from fastapi import APIRouter, HTTPException

from suape.presentation.api.dependencias import VerificarSaudeDep

router = APIRouter(tags=["saúde"])


@router.get("/health")
async def saude(verificar_saude: VerificarSaudeDep) -> dict[str, str]:
    if not await verificar_saude.executar():
        raise HTTPException(status_code=503, detail="Banco indisponível")
    return {"status": "ok"}
