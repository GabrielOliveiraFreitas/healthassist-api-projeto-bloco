# HealthAssist API — Triagem Médica

> **Repositório (GitHub):** https://github.com/GabrielOliveiraFreitas/healthassist-api-projeto-bloco  
> Entrega do TP5 na branch `entrega-tp5` (PR #2). Índice: [`ENTREGA_TP5.md`](ENTREGA_TP5.md).

API de triagem médica com autenticação JWT, construída em FastAPI: **Projeto de Bloco completo (TP1 a TP5)**
de *Análise e Segurança de Agentes de IA*. Foco: **LGPD de Saúde + Proteção contra DoS**.

- **Dupla:** Gabriel Oliveira Freitas (API, segurança e pentest) · Lucas Freitas Fernandes (dados, ML e agente)
- **Repositório:** https://github.com/GabrielOliveiraFreitas/healthassist-api-projeto-bloco
- **Pentest cruzado (TP4/TP5):**
  - **Nós atacamos:** Helena e Maria Paula, TourShield API (`http://127.0.0.1:8800`, laboratório local autorizado). Ver `pentest/relatorio-final.md`
  - **Fomos atacados por:** Francisco e Herbert. A resposta ao relatório deles está em `pentest/resposta-colega.md`

## Mapa da entrega final

| Etapa | O que foi feito | Onde está |
|---|---|---|
| TP1 | Dataset, EDA inicial, API + JWT, DFD/CIA | `eda/eda_medpt.ipynb`, `eda/eda.md`, `app/`, `docs/DFD.md` |
| TP2 | Heatmap, teste de hipótese, relatório EDA, OWASP + ZAP | `eda/eda_medpt.ipynb`, `eda/eda_report_tp2.md`, `docs/zap-report.html`, `docs/owasp-zap-findings.md` |
| TP3 | Regressão (R²/RMSE), pergunta de classificação, plano T2, pytest + CI | `eda/regressao_medpt.ipynb`, `docs/documento_pergunta_classificacao.md`, `docs/planejamento_t2.md`, `tests/`, `.github/workflows/` |
| TP4 | Classificador (TF-IDF + LogReg + GridSearchCV, ROC-AUC), `/classify`, agente, log de pentest | `eda/classificacao_tp4.ipynb`, `models/`, `app/routes/classify.py`, `scripts/agent_triagem.py`, `pentest/log_pentest_tp4.md` |
| TP5 | Agente com `SQLiteSession`, tools Pydantic, `tool_use_behavior`/`tool_choice`, relatório de pentest e resposta ao colega | `scripts/agent_tp5.py`, `docs/agente_tp5.md`, `pentest/relatorio-final.md`, `pentest/resposta-colega.md` |

## Dataset

- **MedPT** ([AKCIT/MedPT](https://huggingface.co/datasets/AKCIT/MedPT)), licença **CC BY 4.0**. Amostra de 5.000 linhas
  (`random_state=42`) em `eda/medpt_amostra.csv`.
- Texto: `question` · Intenção: `question_type` (7 classes). Justificativa e hipóteses em `eda/eda.md`.

## Objetivo do Projeto

Backend de um sistema de atendimento/triagem médica: classifica a **intenção** da pergunta do paciente
(modelo scikit-learn servido em `POST /classify`) e é consumido por um **agente de IA** (OpenAI Agents SDK +
Ollama local) com memória persistente. A API tem persistência (SQLModel), verificação de ownership (BOLA),
headers de segurança, CORS com allowlist e rate limiting. Foi auditada com OWASP ZAP e passou por pentest
adversarial.

## Estrutura de Pastas

```
healthassist-api/
├── app/
│   ├── main.py                 # Entry point: FastAPI app, middlewares, rate limiter
│   ├── config.py               # Variáveis de ambiente (SECRET_KEY, CORS_ORIGINS, etc.)
│   ├── db.py                   # Engine SQLModel + dependency de sessão por requisição
│   ├── rate_limit.py           # Limiter (slowapi) compartilhado
│   ├── models/
│   │   ├── schemas.py          # Pydantic models (request/response, extra="forbid")
│   │   └── entities.py         # Entidades SQLModel (tabelas) — ex.: Triagem
│   ├── routes/
│   │   ├── health.py           # GET /health
│   │   ├── auth.py             # POST /auth/token (rate limited)
│   │   ├── predict.py          # POST /predict (protegida por JWT, persiste Triagem)
│   │   ├── classify.py         # POST /classify (JWT; intenção + probabilidade do modelo)
│   │   └── triagens.py         # GET /triagens/{id} (protegida por JWT + BOLA)
│   ├── middleware/
│   │   └── security_headers.py # HSTS, X-Frame-Options, X-Content-Type-Options, CSP
│   └── security/
│       └── jwt_handler.py      # Geração/validação de JWT
├── tests/                      # Suite pytest (unitários + segurança: auth, BOLA, XSS, SQLi, headers, rate limit)
├── eda/                        # Notebooks: EDA (eda_medpt), regressão (TP3), classificação (TP4) + relatórios
├── models/                     # intent_classifier.joblib + manifest.json (sha256, métricas)
├── scripts/
│   ├── seed.py                 # Cria usuários de teste (admin/alice/bob) e triagens de exemplo
│   ├── agent_triagem.py        # Agente TP4 (Agent + Runner + @function_tool → /classify)
│   └── agent_tp5.py            # Agente TP5 (SQLiteSession, tools Pydantic, tool_use_behavior/tool_choice)
├── pentest/                    # Log TP4, relatório final TP5, resposta ao colega e evidências
├── .github/workflows/security-tests.yml  # CI: pytest a cada push/PR
├── docs/
│   ├── DFD.md                  # Data flow diagram + trust boundaries + CIA
│   ├── owasp-zap-findings.md   # Findings do scan OWASP ZAP e como foram tratados
│   ├── auditoria_final_tp3.md  # Checklist de segurança + prontidão para pentest
│   └── planejamento_t2.md      # Pendências do pentest (adversário, escopo)
├── requirements.txt
├── requirements-dev.txt        # Dependências extras para rodar os testes
├── .env.example
└── README.md
```

## Instalação

Pré-requisitos: Python 3.10+ (projeto testado com 3.12).

```bash
# 1. Clone o repositório
git clone https://github.com/GabrielOliveiraFreitas/healthassist-api-projeto-bloco.git
cd healthassist-api-projeto-bloco

# 2. Crie e ative um ambiente virtual
python3 -m venv .venv
source .venv/bin/activate      # Linux/Mac
# .venv\Scripts\activate       # Windows

# 3. Instale as dependências (adicione -r requirements-dev.txt para rodar os testes)
pip install -r requirements.txt

# 4. Copie o arquivo de variáveis de ambiente e preencha SECRET_KEY
#    (obrigatória, mínimo 32 caracteres; a API não sobe sem ela)
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"   # cole em SECRET_KEY

# 5. Crie o banco e os usuários de teste (defina SEED_*_PASSWORD no .env)
python -m scripts.seed
```

## Execução

```bash
uvicorn app.main:app --reload
```

A API sobe em `http://localhost:8000` e cria o banco SQLite (`healthassist.db`)
automaticamente no startup. Documentação interativa (Swagger) em
`http://localhost:8000/docs`.

## Testando as rotas

```bash
# Health check (sem autenticação) — deve retornar 200
curl -X GET http://localhost:8000/health

# Obter token JWT
curl -X POST http://localhost:8000/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"alice","password":"<SEED_ALICE_PASSWORD>"}'

# Predict sem token — deve retornar 401
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"symptoms":["febre","tosse"]}'

# Predict com token válido — persiste a triagem e devolve o id
curl -X POST http://localhost:8000/predict \
  -H "Authorization: Bearer <seu_token_aqui>" \
  -H "Content-Type: application/json" \
  -d '{"symptoms":["febre","tosse"]}'

# Consultar a triagem pelo id — só funciona para o dono (BOLA), senão 404
curl http://localhost:8000/triagens/1 \
  -H "Authorization: Bearer <seu_token_aqui>"
```

### Rodando os testes

```bash
pip install -r requirements-dev.txt
pytest tests/   # em outro terminal, com SECRET_KEY definida
```

## Segurança & Autenticação

- Autenticação via JWT (HS256), emitido em `/auth/token` e validado via
  `OAuth2PasswordBearer` (`tokenUrl="auth/token"`).
- Token expira em 1 hora (configurável via `TOKEN_EXPIRATION_HOURS` no `.env`).
- Usuários ficam na tabela `User` (SQLModel); a senha é guardada como hash
  scrypt com salt, nunca em texto puro. Não há credenciais no código: os
  usuários de teste são criados por `scripts/seed.py` com senhas do ambiente.
- `SECRET_KEY` é obrigatória (≥ 32 caracteres) e **não tem valor padrão**: sem
  ela a API recusa subir. Nunca commitar o `.env` real (já está no `.gitignore`).
- **Pydantic `extra="forbid"`** em todos os schemas de entrada (`TokenRequest`,
  `PredictRequest`): qualquer campo fora do schema é rejeitado com 422, em vez
  de ser silenciosamente ignorado.
- **Persistência com SQLModel**: `/predict` grava um registro `Triagem`
  (sintomas + resultado) vinculado ao usuário autenticado. Todo acesso ao banco
  usa queries parametrizadas via ORM (`session.exec(select(...))`), nunca SQL cru.
- **BOLA (Broken Object Level Authorization)**: `GET /triagens/{id}` filtra por
  `id` **e** pelo dono na mesma query. Se o registro não existir ou pertencer a
  outro usuário, a resposta é sempre `404` — evita usar o ID como oráculo para
  descobrir se um recurso de outra pessoa existe.
- **Headers de segurança** (`app/middleware/security_headers.py`): HSTS,
  `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: no-referrer` e Content-Security-Policy — restritivo
  (`default-src 'none'`) nas rotas da API e um pouco mais permissivo só em
  `/docs`/`/redoc`/`/openapi.json`, que precisam carregar os assets do Swagger.
- **CORS com allowlist explícita** (`CORS_ORIGINS` no `.env`, nunca `*`).
- **Rate limiting em `/auth/token`** (`RATE_LIMIT_AUTH`, padrão `5/minute` por
  IP, via `slowapi`) para dificultar brute force de senha: poucas tentativas
  legítimas de login por minuto vs. resistência a ataques automatizados.

Veja [`docs/DFD.md`](docs/DFD.md) para o diagrama de fluxo de dados, trust
boundaries e análise CIA, e [`docs/owasp-zap-findings.md`](docs/owasp-zap-findings.md)
para os achados do scan OWASP ZAP e como cada um foi tratado.

## Status do Projeto

- ✅ TP1: dataset MedPT, EDA, API FastAPI + JWT, DFD + CIA
- ✅ TP2: heatmap + Mann-Whitney, SQLModel, BOLA, headers, CORS, rate limiting, scan ZAP
- ✅ TP3: regressão linear (R²/RMSE), pergunta de classificação, testes + CI/CD com gates, auditoria final
- ✅ TP4: classificador de intenções + `/classify`, agente autônomo, log parcial de pentest (TourShield)
- ✅ TP5: agente com memória persistente, relatório final de pentest, resposta ao pentest recebido

## Notebooks e agente

```bash
pip install -r requirements-dev.txt jupyter pandas matplotlib seaborn
cd eda && jupyter notebook   # eda_medpt.ipynb, regressao_medpt.ipynb, classificacao_tp4.ipynb

# Agente (requer a API rodando e um LLM compatível com OpenAI, ex.: Ollama com qwen2.5:7b)
python scripts/agent_tp5.py conversa "Oi, meu nome e Lucas" --sessao paciente_lucas
python scripts/agent_tp5.py historico --sessao paciente_lucas   # a memória persiste entre execuções
# demais opções (comparar tool_use_behavior / tool_choice): docs/agente_tp5.md
```

## CI/CD e gates de qualidade/segurança

`.github/workflows/security-tests.yml` roda a cada push/PR. O job `gates` só
fica verde se **todas** as etapas passarem:

| Gate | Ferramenta | Falha quando |
|---|---|---|
| Lint | `ruff check` | erro de lint |
| SAST | `bandit -r app -ll` | achado de severidade média/alta no código |
| SCA | `pip-audit -r requirements.txt` | dependência com CVE conhecida |
| Testes + cobertura | `pytest --cov=app --cov-fail-under=90` | qualquer teste falha ou cobertura < 90% |
| DAST | OWASP ZAP API scan autenticado (`scripts/run_dast.sh`) | qualquer alerta não-informativo |

Para o merge ser realmente bloqueado, ative *branch protection* no GitHub
(Settings → Branches → Require status checks → `gates`).

Rodar os gates localmente:

```bash
pip install -r requirements-dev.txt
ruff check . && bandit -r app scripts -ll && pip-audit -r requirements.txt
pytest tests/ -v --cov=app --cov=scripts --cov-fail-under=90
bash scripts/run_dast.sh   # DAST autenticado com ZAP (requer docker)
```

## Teste manual com Burp Suite / ZAP desktop

Suba a API com o seed (`python -m scripts.seed && uvicorn app.main:app`), aponte
o proxy do Burp para `localhost:8000` e use `alice`/`bob` para testar BOLA
(troque o id em `GET /triagens/{id}` com o token de outro usuário: esperado 404).
Para o Intruder em `/auth/token`, o esperado é 429 após 5 tentativas/min por IP.
