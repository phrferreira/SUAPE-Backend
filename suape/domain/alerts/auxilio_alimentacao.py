from typing import Any

CONCEDIDO = "concedido"
SUSPENSO = "suspenso"
REFEICOES = "refeicoes"


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    if not antigo or not novo:
        return []
    mudancas = []
    antes, agora = antigo["participacoes"], novo["participacoes"]
    # Participação já conhecida que volta não é auxílio novo
    concedido = novo["possui"] and not antigo["possui"] and not antes.keys() & agora.keys()
    if concedido:
        mudancas.append({"mudanca": CONCEDIDO, "refeicoes": novo["refeicoes"]})
    if any(suspensa and antes.get(id_) is False for id_, suspensa in agora.items()):
        mudancas.append({"mudanca": SUSPENSO, "refeicoes": {}})
    # Lista vazia de um dos lados é falta de informação, não mudança
    if (
        novo["possui"]
        and not concedido
        and antigo["refeicoes"]
        and novo["refeicoes"]
        and antigo["refeicoes"] != novo["refeicoes"]
    ):
        mudancas.append({"mudanca": REFEICOES, "refeicoes": novo["refeicoes"]})
    return mudancas


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    return f"auxilio_alimentacao:{mudanca['mudanca']}:{foto}"
