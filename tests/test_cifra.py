import pytest
from cryptography.fernet import Fernet, InvalidToken

from suape.infrastructure.security.fernet_cifra_adapter import FernetCifraAdapter


def nova_chave() -> str:
    return Fernet.generate_key().decode()


def test_cifra_e_decifra():
    cifra = FernetCifraAdapter(nova_chave())
    cifrado = cifra.cifrar("token-falso")
    assert "token-falso" not in cifrado
    assert cifra.decifrar(cifrado) == "token-falso"


def test_chave_antiga_ainda_decifra_depois_da_troca():
    antiga, nova = nova_chave(), nova_chave()
    cifrado = FernetCifraAdapter(antiga).cifrar("token-falso")
    assert FernetCifraAdapter(f"{nova},{antiga}").decifrar(cifrado) == "token-falso"
    with pytest.raises(InvalidToken):
        FernetCifraAdapter(nova).decifrar(cifrado)


def test_chave_ausente_ou_invalida_falha():
    for chaves in ("", "chave-invalida"):
        with pytest.raises(ValueError):
            FernetCifraAdapter(chaves)
