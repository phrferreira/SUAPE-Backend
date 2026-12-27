# 0006: resumo diário

26/12/2026

- **Frequência e calendário não foram vistos com dados reais.** Os normalizadores e as fixtures seguem só a documentação da API, que também não diz o formato de `data_limite`. São aceitos `2026-05-20`, com ou sem hora, e `20/05/2026`; outro formato vai para o log e não gera lembrete.
- **O resumo não chama o SUAP.** A cada minuto o worker procura quem já chegou na `hora_resumo` (hora de Fortaleza) e lê só as fotos guardadas.
- **Um resumo por dia**, marcado em `alunos.ultimo_resumo` na mesma transação que guarda os lembretes. Se o worker estava parado na hora, o resumo sai quando ele voltar, no mesmo dia. Mudar a hora depois de receber não gera um segundo.
- **Lembrete não enviado no dia é descartado**, porque "amanhã" já estaria errado. Até lá, cada ciclo tenta de novo. O resumo seguinte monta outra vez o que ainda vale, como frequência e calendário. Quem está pausado, sem e-mail ou precisa entrar de novo não acumula lembretes.
- **A chave leva a data**, como `prazo:7:2026-05-20:vespera`. No plano era só `prazo:7:vespera`, e um prazo adiado não lembraria outra vez.
- **Calendário e avaliação saem no primeiro resumo possível.** O normal é 3 dias antes e na véspera; se aquele resumo falhou, sai no seguinte, enquanto a data não passar.
- **Frequência baixa avisa uma vez por limite em cada período**, mesmo que suba e caia de novo. No começo do período, uma única falta já pode gastar o aviso. Quem cai direto abaixo de 75% recebe só esse. Sem nenhuma falta, ou com a disciplina encerrada, não avisa.
- **Eventos de frequência ficam 400 dias, e não 90**, porque a chave precisa durar o período inteiro, que pode ser anual.
- **Os limites valem para todos** (`LIMITES_FREQUENCIA`). Uma escolha por aluno precisaria de coluna e tela próprias.
- **O assunto do resumo só diz quantos lembretes há**: ele aparece na tela bloqueada do celular.
- **O worker antigo não conhece as fontes novas**, como nas etapas 4 e 5: pare-o antes de ligar esta versão.
