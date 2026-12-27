from collections.abc import Collection, Iterable, Mapping
from typing import Any

GERAL = "geral"
# Começo dos textos de `situacao` de quem já não assiste às aulas
ENCERRADAS = ("aprovad", "reprovad", "trancad", "cancelad", "dispensad")


def lembrar(
    periodo: str,
    geral: Mapping[str, Any],
    boletim: Mapping[str, dict[str, Any]],
    limites: Collection[int],
    ja_avisados: Collection[str],
) -> list[tuple[str, dict[str, Any]]]:
    """Uma vez por limite no período. Quem cai direto abaixo do menor recebe só esse."""
    lembretes = []
    for alvo, disciplina, frequencia in _frequencias(geral, boletim):
        cruzados = [limite for limite in limites if frequencia < limite]
        if not cruzados:
            continue
        menor = min(cruzados)
        # Subir de 70% para 78% não é cair abaixo de 80%
        if any(_chave(periodo, alvo, n) in ja_avisados for n in limites if n <= menor):
            continue
        dados = {"disciplina": disciplina, "frequencia": frequencia, "limite": menor}
        lembretes.append((_chave(periodo, alvo, menor), dados))
    return lembretes


def _frequencias(
    geral: Mapping[str, Any], boletim: Mapping[str, dict[str, Any]]
) -> Iterable[tuple[str, str | None, float]]:
    # Sem nenhuma falta, um percentual baixo é só aula que ainda não aconteceu
    if geral.get("faltas"):
        yield GERAL, None, geral["percentual"]
    for codigo, disciplina in boletim.items():
        if (disciplina["situacao"] or "").casefold().startswith(ENCERRADAS):
            continue
        frequencia = _numero(disciplina["frequencia"])
        if disciplina["faltas"] and frequencia is not None:
            yield codigo, disciplina["disciplina"], frequencia


def _numero(valor: Any) -> float | None:
    try:
        return float(str(valor).replace(",", "."))
    except ValueError:
        return None


def _chave(periodo: str, alvo: str, limite: int) -> str:
    return f"frequencia_baixa:{periodo}:{alvo}:{limite}"
