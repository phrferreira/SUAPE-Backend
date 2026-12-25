# 0004: restaurante e assistência

25/12/2026

- **Nada aqui foi visto com dados reais.** As três rotas responderam na conta testada, mas com listas vazias. Os normalizadores e as fixtures seguem só a documentação da API.
- **Falta é o dia com `conta_strike` verdadeiro e situação `ausente` ou `falta_registrada`.** Uma situação fora da documentação vai para o log e o dia fica fora da foto: depois do ajuste, o aviso ainda sai.
- **Restaurante sem filtro de mês.** A rota aceitou `mes=2026-12`, mas não dá para saber se filtrou. Se o padrão for o mês atual, uma falta do último dia lançada só no mês seguinte não vira aviso.
- **Justificativa avisa qualquer troca de `status`**, com o texto do SUAP, porque os valores possíveis não são documentados. Cancelar a própria justificativa também avisa. Uma que já aparece analisada não avisa.
- **Justificativas de 90 dias atrás até 30 dias à frente**, porque a análise pode sair no mês seguinte. O SUAP exige `data_inicio` e `data_fim` juntos e responde 400 se faltar uma, o que a documentação não diz. O texto escrito pelo aluno não é guardado.
- **Auxílio avisa concessão, suspensão e mudança de refeições ou dias.** Fim do auxílio e volta de uma suspensão não avisam: não estão no plano.
- **HTTP 400 e 422 não contam como queda do SUAP.** Um filtro recusado é erro nosso e não pode pausar as consultas dos outros alunos.
- **O worker antigo não conhece as fontes novas.** Pare-o antes de ligar esta versão: ele falha ao ler fotos de restaurante, justificativas ou auxílio.
