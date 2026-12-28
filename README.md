# SUAPE Backend

API e worker do SUAPE, que avisa o aluno por e-mail quando algo muda no SUAP. Não é um sistema oficial do IFRN.

## Estrutura

Clean architecture: cada camada só conhece as que estão acima dela nesta lista. A `presentation` também monta as peças.

```
suape/
  domain/           regras em Python puro
    alerts/         compara snapshots e gera as mudanças
    reminders/      lê os snapshots e gera os lembretes do resumo
  application/      o que o sistema faz
    use_cases/      um módulo por caso de uso
    ports/          contratos que a infraestrutura implementa
  infrastructure/   detalhes técnicos
    database/       SQLAlchemy: conexão, modelos e repositórios
    suap/           cliente OAuth2; sources/ normaliza as respostas
    email/          templates e envio pelo Resend
    security/       cifra dos tokens e assinatura dos links
    config.py       variáveis de ambiente
  presentation/     entradas do sistema
    api/            FastAPI: login, termo, preferências, descadastro
    worker/         APScheduler: ciclo de consultas e resumo diário
migrations/         Alembic
tests/              testes e fixtures sem dados reais
docs/decisions/     uma nota curta por decisão
```

## Rodar localmente

Precisa de [uv](https://docs.astral.sh/uv/) e Docker.

1. Instale as dependências: `uv sync`
2. Copie `.env.example` para `.env` e preencha `CHAVES_CIFRA` (o comando está no arquivo).
3. Suba o banco: `docker compose up -d`
4. Aplique as migrações: `uv run alembic upgrade head`
5. Suba a API: `uv run uvicorn suape.presentation.api.main:criar_app --factory --reload`
6. Em outro terminal, suba o worker: `uv run python -m suape.presentation.worker`

Para entrar com o SUAP, preencha `SUAP_CLIENT_ID` e `SUAP_CLIENT_SECRET` no `.env` e abra <http://localhost:8000/auth/login?termo=2026-12-27>. O `termo` é a versão aceita, a mesma de <http://localhost:8000/termo>; sem ela, um cadastro novo volta com `?erro=termo_pendente`. Depois do login a API volta para `FRONT_URL`, com `?novo=1` se a conta acabou de ser criada; sem o site no ar, confira o cadastro em <http://localhost:8000/me>.

A API responde em <http://localhost:8000/health> e a documentação fica em <http://localhost:8000/docs>.

O worker consulta o SUAP a cada `CICLO_MINUTOS`. A primeira consulta só guarda a foto dos dados; os avisos começam na mudança seguinte. Sem `RESEND_API_KEY` e `EMAIL_REMETENTE`, os avisos ficam guardados no banco e saem quando os dois forem preenchidos. <http://localhost:8000/health/worker> mostra se o último ciclo terminou no prazo.

O resumo diário sai na hora que o aluno escolheu (`hora_resumo`, 7h por padrão, no horário de Fortaleza) e só lê o que o worker já guardou. `LIMITES_FREQUENCIA` define abaixo de quais percentuais a frequência vira lembrete.

## Dados do aluno

- **Termo:** o site mostra o texto de `GET /termo` e manda a versão aceita em `/auth/login?termo=`. Sem o aceite, nada é guardado e o worker não consulta. O texto e a versão ficam em `suape/domain/termo.py`; preencha `EMAIL_CONTATO` antes de abrir para outras pessoas.
- **Trocar o e-mail:** `POST /me/email` manda um link ao endereço novo, que só passa a valer depois do clique. Precisa do Resend configurado.
- **Apagar a conta:** `DELETE /me`, ou o link no fim de cada e-mail. Remove o aluno e tudo que é dele.

## Adicionar um aviso

1. Fonte: em `infrastructure/suap/sources/`, `caminho(chave)` e `normalizar(itens)`; registre em `suap_consulta_adapter.py` e em `domain/fonte.py`, com o intervalo.
2. Aviso: em `domain/alerts/`, `comparar(antigo, novo)` e `chave_unica(mudanca, foto)`; registre em `registro.py`.
3. Consulta: se a fonte for nova, chame-a em `use_cases/consultar_aluno.py` (em `FONTES_AVULSAS`, se não depender do período nem dos diários).
4. E-mail: o texto fica em `infrastructure/email/conteudo.py`.
5. Testes: duas fixtures (antes e depois), sem dados reais, em `tests/test_avisos.py`.

Para um lembrete do resumo, o passo 2 muda: em `domain/reminders/`, `lembrar(...)` devolve a chave e os dados; registre em `registro.py`, com as fontes. Os testes ficam em `tests/test_lembretes.py`.

## Verificar

```
uv run ruff check
uv run ruff format --check
uv run pytest
```

Os testes precisam do banco do `docker compose` no ar. Eles recriam um banco separado, com o final `_test`, e não tocam no seu.
