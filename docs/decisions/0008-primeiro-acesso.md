# 0008: primeiro acesso

28/12/2026

- **O login que cria a conta volta ao site com `?novo=1`.** Sem isso, todos cairiam em `/` e o site não teria como abrir os primeiros passos. Os outros logins continuam voltando para `/`.
- **Nada novo no banco.** O sinal sai do próprio cadastro: o Postgres diz se a linha foi criada ou atualizada. Não precisa de migração.
- **O sinal aparece uma vez só.** Quem fecha a aba nos primeiros passos cai nas preferências na próxima visita. A conta já nasce ativa, com tudo ligado, então nenhum aviso se perde.
- **`?novo=1` só escolhe a tela.** Qualquer um pode escrevê-lo no endereço, então o site ainda confere a sessão em `GET /me`.
- **Quem apaga a conta e volta conta como novo.**
