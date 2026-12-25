"""Um módulo por fonte de dados do SUAP (boletim, restaurante, ...).

Cada fonte define `normalizar(resposta)`, que traduz a resposta do SUAP para os campos
guardados no snapshot. Vários avisos podem usar a mesma fonte.
"""
