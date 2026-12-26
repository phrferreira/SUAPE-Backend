# 0005: fórum e avaliações

26/12/2026

- **Nada aqui foi visto com dados reais.** Os normalizadores e as fixtures seguem só a documentação da API.
- **Um só aviso (`topico`) para tópicos e respostas**, como no plano: tópico novo de outra pessoa, ou resposta de outra pessoa num tópico do aluno. Resposta em tópico alheio não avisa.
- **A chave separa tópico de resposta**, porque os ids vêm de tabelas diferentes e podem coincidir.
- **O texto dos tópicos e das respostas não é guardado.** O e-mail leva só o título e quem escreveu.
- **Avaliação sem data fica fora da foto.** Quando a data aparece, o aviso sai. Mudança de data de uma avaliação já conhecida não avisa: não está no plano.
- **Tópicos e avaliações a cada 3 horas**, como no plano. Tópicos somam uma chamada por diário: com 14 diários, um ciclo a cada 3 horas fica uns 14 segundos mais longo, só pela pausa.
- **O worker antigo não conhece as fontes novas**, como na etapa 4: pare-o antes de ligar esta versão.
