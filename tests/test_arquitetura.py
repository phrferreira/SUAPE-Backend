"""Garante a regra de dependência: as camadas de dentro não conhecem as de fora."""

import ast
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent / "suape"

PERMITIDAS = {
    "domain": {"domain"},
    "application": {"domain", "application"},
    "infrastructure": {"domain", "application", "infrastructure"},
}
SO_BIBLIOTECA_PADRAO = {"domain", "application"}


def modulos_importados(codigo: str) -> set[str]:
    modulos = set()
    for no in ast.walk(ast.parse(codigo)):
        if isinstance(no, ast.Import):
            modulos.update(nome.name for nome in no.names)
        elif isinstance(no, ast.ImportFrom):
            assert no.level == 0, "Use imports absolutos"
            modulos.update(f"{no.module}.{nome.name}" for nome in no.names)
    return modulos


def violacoes(camada: str, codigo: str) -> list[str]:
    erros = []
    for modulo in modulos_importados(codigo):
        partes = modulo.split(".")
        if partes[0] == "suape":
            if len(partes) < 2 or partes[1] not in PERMITIDAS[camada]:
                erros.append(modulo)
        elif camada in SO_BIBLIOTECA_PADRAO and partes[0] not in sys.stdlib_module_names:
            erros.append(modulo)
    return erros


@pytest.mark.parametrize("camada", PERMITIDAS)
def test_camada_respeita_a_regra_de_dependencia(camada):
    arquivos = list((RAIZ / camada).rglob("*.py"))
    assert arquivos
    erros = {
        str(arquivo.relative_to(RAIZ)): encontradas
        for arquivo in arquivos
        if (encontradas := violacoes(camada, arquivo.read_text(encoding="utf-8")))
    }
    assert not erros


def test_a_verificacao_pega_import_proibido():
    assert violacoes("domain", "import sqlalchemy")
    assert violacoes("domain", "from suape.application import ports")
    assert violacoes("application", "from suape import infrastructure")
    assert not violacoes("application", "from suape.domain import alerts\nimport logging")
