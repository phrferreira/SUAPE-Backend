# 0001: estrutura do backend

25/12/2026

- **Clean architecture em quatro camadas:** `domain`, `application`, `infrastructure` e `presentation`. As dependências apontam para o domínio, e `tests/test_arquitetura.py` falha se alguém quebrar a regra.
- **Nomes de pastas em inglês.** Arquivos, classes e tabelas seguem em português.
- **Portas só quando um caso de uso ou adapter precisa delas.** Nada de interface criada por antecipação.
- **Repositório só do backend.** A pasta `backend/` do documento de fluxos virou a raiz, e o front fica em outro repositório.
- **Fontes separadas de avisos.** Nota, situação e falta vêm do mesmo boletim. A fonte (infraestrutura) normaliza uma vez; cada aviso (domínio) só compara.
- **Tokens cifrados desde a etapa 2.** A cifra já existe, para nenhum token ser gravado em texto puro. Aceita mais de uma chave, para permitir troca.
- **APScheduler 3.x.** A versão 4 ainda é pré-lançamento.
- **asyncpg na API, no worker e no Alembic**, com uma única `DATABASE_URL`.
