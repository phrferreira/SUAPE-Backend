from datetime import timedelta

from suape.presentation.worker.__main__ import criar_agendador


async def ciclo_vazio() -> None: ...


def test_ciclo_usa_o_intervalo_da_config(config):
    agendador = criar_agendador(
        config.model_copy(update={"ciclo_minutos": 7}), ciclo_vazio, ciclo_vazio
    )
    job = agendador.get_job("ciclo")
    assert job.trigger.interval == timedelta(minutes=7)
    assert job.max_instances == 1
    # Uma hora como 23:59 só é atendida se o resumo for verificado a cada minuto
    assert agendador.get_job("resumo").trigger.interval == timedelta(minutes=1)
