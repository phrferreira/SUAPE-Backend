# 0007: segurança e LGPD

27/12/2026

- **Nada é guardado antes do aceite do termo.** A versão aceita vai em `/auth/login?termo=` e fica no cookie cifrado do login. No retorno, sem o aceite, os tokens são descartados e o site recebe `?erro=termo_pendente`. Quem já aceitou a versão atual entra sem repetir.
- **Mudar o termo pede novo aceite só no próximo login.** O worker continua para quem aceitou uma versão anterior; `/me` mostra `termo_pendente` para o site avisar.
- **Contas de antes do termo ficam paradas até o aceite.** Os dados delas continuam no banco.
- **Trocar o e-mail exige um clique no endereço novo.** Antes, `PATCH /me` aceitava qualquer um, e um erro de digitação mandaria notas a um desconhecido. O link vale 24 horas, uma vez, e só para o último pedido. Um pedido a cada 5 minutos, para o SUAPE não servir para encher a caixa de alguém. O e-mail que vem do SUAP não precisa de confirmação.
- **Os links dos e-mails abrem páginas da própria API.** Funcionam sem login e sem o site. O GET só mostra o botão, porque antivírus e provedores abrem links sozinhos; quem muda algo é o POST.
- **O descadastro apaga tudo na hora, também pelo botão do Gmail** (`List-Unsubscribe`, RFC 8058), como no plano. O link não vence, então quem receber um e-mail encaminhado consegue apagar a conta. O dano é pequeno: basta se cadastrar de novo.
- **Links assinados com HMAC, e não Fernet.** O Fernet muda a cada chamada, e o reenvio de um lote precisa sair igual para o Resend não duplicar. A chave deriva de `CHAVES_CIFRA`: tirar uma chave antiga da lista invalida os links assinados com ela.
- **O log de acesso não mostra parâmetros da URL**, que levavam o código do OAuth e agora levariam os tokens dos links. Um proxy na frente da API precisa do mesmo cuidado.
- **Apagar a conta não revoga a autorização no SUAP.** O SUAPE apaga a cópia dos tokens; não foi verificado se o SUAP tem uma rota de revogação.
- **A conferir antes de abrir para a turma:** o texto do termo com alguém que conheça a LGPD, principalmente porque parte dos alunos do integrado é menor de 18 anos.
