# 0003: worker e avisos de ensino

25/12/2026

- **Evento e snapshot na mesma transação; o e-mail só depois.** Se algo falhar no meio, o aviso continua pendente no banco. O snapshot só é trocado se ainda for o que foi lido, então duas execuções juntas não duplicam.
- **A chave do evento inclui a foto anterior** nos valores que vão e voltam (nota, situação, faltas). Com só o valor na chave, uma nota 8, 9 e 8 de novo perderia o último aviso.
- **Cada e-mail é um lote gravado antes do envio.** O reenvio repete o mesmo conteúdo com a mesma chave de idempotência, que o Resend respeita por 24 horas.
- **Primeira foto em silêncio**, também para um diário ou disciplina que acabou de aparecer.
- **Resposta vazia ou incompleta não apaga o que já se sabia.** No boletim fica o último valor; nas listas, só o id do que sumiu.
- **Período atual é o mais recente com diários.** Quando ele muda, o boletim do anterior segue por 60 dias, porque notas finais ainda saem.
- **Aviso desligado apaga a foto se nenhum outro usa a fonte.** Ao religar, começa do zero. Quem pausa a conta recebe na volta o que mudou.
- **Falhas:** 403 e 404 adiam só aquela fonte por um dia; 429 ou três falhas seguidas pausam as consultas, de 30 minutos até 4 horas. Só `invalid_grant` pede novo login: um erro no app OAuth não pode derrubar todos os alunos.
- **Tabela `ciclos`, além das cinco do plano.** Registra que o worker está vivo e quantas consultas faz. `/health/worker` é separado do `/health` para um worker parado não reiniciar a API.
- **Uma chamada por vez, com 1 segundo de pausa** (`SUAP_PAUSA_SEGUNDOS`). Um aluno com 14 diários leva cerca de 40 segundos por ciclo, então perto de 45 alunos o ciclo passa de 30 minutos.
- **Formato visto em conta real:** boletim, mensagens e materiais. Trabalhos seguem só a documentação da API.
