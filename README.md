# SUAPE Backend

API e worker do SUAPE, que avisa o aluno por e-mail quando algo muda no SUAP. Não é um sistema oficial do IFRN.

## Estrutura

Clean architecture: cada camada só conhece as que estão acima dela nesta lista. A `presentation` também monta as peças.

```
suape/
  domain/           regras em Python puro
    alerts/         compara snapshots e gera as mudanças
  application/      o que o sistema faz
    use_cases/      um módulo por caso de uso
    ports/          contratos que a infraestrutura implementa
  infrastructure/   detalhes técnicos
    database/       SQLAlchemy: conexão, modelos e repositórios
    suap/           cliente OAuth2; sources/ normaliza as respostas
    email/          templates e envio pelo Resend
    security/       cifra dos tokens
    config.py       variáveis de ambiente
  presentation/     entradas do sistema
    api/            FastAPI: login, preferências, descadastro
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

Para entrar com o SUAP, preencha `SUAP_CLIENT_ID` e `SUAP_CLIENT_SECRET` no `.env` e abra <http://localhost:8000/auth/login>. Depois do login a API volta para `FRONT_URL`; sem o site no ar, confira o cadastro em <http://localhost:8000/me>.

A API responde em <http://localhost:8000/health> e a documentação fica em <http://localhost:8000/docs>.

## Verificar

```
uv run ruff check
uv run ruff format --check
uv run pytest
```

Os testes precisam do banco do `docker compose` no ar. Eles recriam um banco separado, com o final `_test`, e não tocam no seu.
