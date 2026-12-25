# 0002: login e cadastro

25/12/2026

- **Do SUAP, só id, nome e e-mail.** `/api/rh/meus-dados/` também devolve CPF, RG e filiação. O adapter descarta o resto e nunca põe o corpo da resposta em log ou exceção.
- **O nome vem de `nome_usual`.** A documentação da API diz `nome`, que fica como alternativa.
- **Avisos vão para o e-mail escolar.** Ele vem de `email_escolar`, em `/api/ensino/meus-dados-aluno/`; o `email` de `meus-dados` é o acadêmico, que os alunos quase não abrem e só serve de reserva. Vale para cadastros novos: entrar de novo não troca o e-mail.
- **OAuth com `state` e PKCE.** Os dois ficam num cookie cifrado de 10 minutos, apagado no retorno.
- **Sessão num cookie cifrado de 30 dias**, `HttpOnly` e `SameSite=Lax`, sem tabela de sessões. O site e a API precisam ficar no mesmo domínio principal (por exemplo `suape.x` e `api.suape.x`). O logout apaga o cookie, mas não invalida uma cópia dele.
- **Quem entra de novo mantém e-mail, preferências e pausa.** O login só troca os tokens, atualiza o nome e tira o aluno de `precisa_login`.
- **`email_aviso` pode ficar vazio** quando o SUAP não informa e-mail.
