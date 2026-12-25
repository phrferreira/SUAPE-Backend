from datetime import timedelta

from suape.presentation.worker.__main__ import criar_agendador


def test_ciclo_usa_o_intervalo_da_config(config):
    agendador = criar_agendador(config.model_copy(update={"ciclo_minutos": 7}))
    (job,) = agendador.get_jobs()
    assert job.trigger.interval == timedelta(minutes=7)
    assert job.max_instances == 1
