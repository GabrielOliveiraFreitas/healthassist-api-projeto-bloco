# Entrega — TP5 (Projeto de Bloco · HealthAssist)

## 🔗 Repositório no GitHub

- **Repositório:** https://github.com/GabrielOliveiraFreitas/healthassist-api-projeto-bloco
- **Branch de entrega:** [`entrega-tp5`](https://github.com/GabrielOliveiraFreitas/healthassist-api-projeto-bloco/tree/entrega-tp5)
- **Pull Request:** https://github.com/GabrielOliveiraFreitas/healthassist-api-projeto-bloco/pull/2

## Dupla

| Responsável | Frente | Entregável do TP5 |
|-------------|--------|-------------------|
| **Lucas Freitas Fernandes** | Parte de dados / agente | `scripts/agent_tp5.py`, `docs/agente_tp5.md`, `tests/test_agent_tp5.py` |
| **Gabriel Oliveira Freitas** | Parte de segurança / pentest | `pentest/relatorio-final.md`, `pentest/resposta-colega.md`, `pentest/evidencias/` |

## Mapa dos entregáveis do TP5

### Agente com memória persistente e controle de comportamento (parte de dados)
- `scripts/agent_tp5.py` — `SQLiteSession` (memória entre execuções), duas `@function_tool`
  com inputs Pydantic tipados (`/classify` e `/triagens/{id}`), `tool_use_behavior=stop_on_first_tool`
  e `tool_choice`.
- `docs/agente_tp5.md` — documentação e demonstração da memória persistente entre sessões.
- `tests/test_agent_tp5.py` — testes das tools e das configurações do agente.

### Pentest adversarial contra a TourShield API (parte de segurança)
- **[`pentest/relatorio-final.md`](pentest/relatorio-final.md)** — relatório técnico completo:
  sumário executivo, metodologia, **4 vulnerabilidades com CVSS e PoC verificável**
  (V-01 bypass de rate-limit via `X-Forwarded-For`; V-02 DoS por ausência de rate-limit/cota;
  V-03 OpenAPI público + fingerprint; V-04 ausência de TLS) e seção de cobertura
  metodológica (SQLi/NoSQL/GraphQL/XSS/mass assignment/race/SSRF/XXE/JWT — testados e não encontrados).
- **[`pentest/resposta-colega.md`](pentest/resposta-colega.md)** — causa-raiz + correção técnica
  específica dos 5 achados reportados pelo colega na HealthAssist API.
- **[`pentest/evidencias/injecao/`](pentest/evidencias/injecao/)** — saídas de **sqlmap 1.10.12**,
  SQLi manual, NoSQL/XSS e recon/GraphQL/SSRF/XXE.
- **[`pentest/evidencias/avancados/`](pentest/evidencias/avancados/)** — PoC do bypass de rate-limit
  via `X-Forwarded-For` e **Arjun 2.2.7** (mass assignment).
- **[`docs/TPs/pentest-healthassist-achados/`](docs/TPs/pentest-healthassist-achados/)** — relatório
  recebido do colega (insumo da resposta).

> Todos os ataques foram executados **apenas** contra uma cópia local autorizada da API da colega,
> em `127.0.0.1`, em exercício acadêmico com autorização mútua por escrito. Nenhum sistema de
> produção foi envolvido.
