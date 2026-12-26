from typing import Any

TOPICO = "topico"
RESPOSTA = "resposta"


def comparar(antigo: dict[str, Any], novo: dict[str, Any]) -> list[dict[str, Any]]:
    """Tópico novo de outra pessoa, ou resposta nova de outra pessoa num tópico do aluno."""
    mudancas = []
    for id_, topico in novo.items():
        if not topico["proprio"]:
            if id_ not in antigo:
                mudancas.append(_mudanca(TOPICO, id_, topico["titulo"], topico["usuario"]))
            continue
        # O aluno pode ter criado o tópico e recebido a resposta entre duas consultas
        conhecidas = antigo[id_]["respostas"] if id_ in antigo else {}
        mudancas += [
            _mudanca(RESPOSTA, resposta_id, topico["titulo"], resposta["usuario"])
            for resposta_id, resposta in topico["respostas"].items()
            if resposta_id not in conhecidas and not resposta["proprio"]
        ]
    return mudancas


def chave_unica(mudanca: dict[str, Any], foto: str) -> str:
    # Tópicos e respostas têm ids de tabelas diferentes, que podem coincidir
    return f"topico:{mudanca['mudanca']}:{mudanca['id']}"


def _mudanca(tipo: str, id_: str, titulo: str | None, usuario: str | None) -> dict[str, Any]:
    return {"mudanca": tipo, "id": id_, "titulo": titulo, "usuario": usuario}
