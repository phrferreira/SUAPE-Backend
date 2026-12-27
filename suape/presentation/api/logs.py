import logging


def esconder_parametros(registro: logging.LogRecord) -> bool:
    """O log de acesso mostra só o caminho: os parâmetros levam o código do SUAP e tokens."""
    if isinstance(registro.args, tuple) and len(registro.args) == 5:
        cliente, metodo, caminho, versao, status = registro.args
        registro.args = (cliente, metodo, str(caminho).split("?")[0], versao, status)
    return True


def proteger_log_de_acesso() -> None:
    logging.getLogger("uvicorn.access").addFilter(esconder_parametros)
