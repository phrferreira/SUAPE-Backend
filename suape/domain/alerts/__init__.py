"""Um módulo por aviso (nota, material, ...).

Cada aviso define `comparar(antigo, novo)`, sobre snapshots já normalizados, e
`chave_unica(mudanca, foto)`, que impede e-mail repetido. `foto` identifica o snapshot
anterior: entra na chave dos valores que podem ir e voltar (nota 8, 9 e 8 de novo).
O aviso novo entra na lista de `registro.py`.
"""
