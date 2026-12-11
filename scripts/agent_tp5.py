"""TP5 - Agente de triagem com memoria persistente e controle de comportamento.

- Memoria persistente com SQLiteSession (o historico fica em data/sessoes_agente.db
  e sobrevive entre execucoes, usando o mesmo ID de conversa).
- Duas @function_tool com inputs Pydantic tipados:
    classificar_intencao -> POST /classify
    consultar_triagem    -> GET /triagens/{id}
- Demonstracao de tool_use_behavior="stop_on_first_tool" e de tool_choice.

Uso:
    python scripts/agent_tp5.py conversa "mensagem do paciente" [--sessao ID]
    python scripts/agent_tp5.py historico [--sessao ID]
    python scripts/agent_tp5.py comparar [--casos a|b|todos]

Variaveis de ambiente:
    HEALTHASSIST_URL, AGENT_USER, AGENT_PASSWORD  (API HealthAssist, iguais ao TP4)
    LLM_BASE_URL, LLM_MODEL, LLM_API_KEY_ENV      (backend do LLM)
    LLM_MAX_TOKENS                                (opcional, limite por resposta)

Backend do LLM: qualquer endpoint compativel com a API da OpenAI. O padrao e o
Ollama local (qwen2.5:7b). LLM_API_KEY_ENV e o NOME da variavel que guarda a
chave (ex.: GROQ_API_KEY), para a chave nunca aparecer em comando nem em arquivo.
Exemplo com Groq:
    LLM_BASE_URL=https://api.groq.com/openai/v1 LLM_MODEL=openai/gpt-oss-120b \
    LLM_API_KEY_ENV=GROQ_API_KEY python scripts/agent_tp5.py comparar --casos b
OLLAMA_URL e OLLAMA_MODEL (nomes do TP4) continuam aceitos como fallback.
"""

import argparse
import asyncio
import os
from pathlib import Path

import httpx
from agents import (
    Agent,
    ModelSettings,
    OpenAIChatCompletionsModel,
    Runner,
    SQLiteSession,
    ToolCallItem,
    ToolCallOutputItem,
    function_tool,
    set_tracing_disabled,
)
from openai import AsyncOpenAI
from pydantic import BaseModel, Field, ValidationError

HEALTHASSIST_URL = os.getenv("HEALTHASSIST_URL", "http://127.0.0.1:8711")
AGENT_USER = os.getenv("AGENT_USER", "alice")
AGENT_PASSWORD = os.getenv("AGENT_PASSWORD", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/v1")
LLM_MODEL = os.getenv("LLM_MODEL") or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
LLM_API_KEY_ENV = os.getenv("LLM_API_KEY_ENV", "")
# Opcional: limite de tokens por resposta (planos gratuitos limitam tokens/minuto).
LLM_MAX_TOKENS = int(os.environ["LLM_MAX_TOKENS"]) if os.getenv("LLM_MAX_TOKENS") else None
# O Ollama nao exige chave; o cliente da OpenAI so precisa de um valor nao vazio.
LLM_API_KEY = os.getenv(LLM_API_KEY_ENV, "") if LLM_API_KEY_ENV else "ollama"

DB_SESSOES = Path(__file__).resolve().parent.parent / "data" / "sessoes_agente.db"

set_tracing_disabled(True)
if not LLM_API_KEY:
    raise SystemExit(f"Variavel {LLM_API_KEY_ENV} (chave do LLM) nao definida.")
_llm_client = AsyncOpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY)
_token_cache: dict[str, str] = {}


def _get_token() -> str:
    if "token" not in _token_cache:
        resp = httpx.post(
            f"{HEALTHASSIST_URL}/auth/token",
            json={"username": AGENT_USER, "password": AGENT_PASSWORD},
            timeout=10,
        )
        resp.raise_for_status()
        _token_cache["token"] = resp.json()["access_token"]
    return _token_cache["token"]


def _headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {_get_token()}"}


# Inputs das tools como modelos Pydantic tipados.
# As funcoes recebem parametros planos (o schema que o SDK gera fica plano, no
# formato que o qwen2.5 envia) e validam os argumentos instanciando o BaseModel
# logo no inicio. Com o BaseModel direto como parametro, o SDK gerava um schema
# aninhado ({"consulta": {"triagem_id": ...}}), o qwen mandava {"triagem_id": 3}
# e toda chamada falhava com "consulta: Field required".
class TextoPaciente(BaseModel):
    texto: str = Field(min_length=1, max_length=4000, description="Mensagem do paciente")


class ConsultaTriagem(BaseModel):
    triagem_id: int = Field(gt=0, description="Numero (ID) da triagem/atendimento do paciente")


def _erro_validacao(tool: str, exc: ValidationError) -> str:
    detalhes = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
    return f"Argumentos invalidos para {tool} ({detalhes}). Corrija e tente de novo."


@function_tool
def classificar_intencao(texto: str) -> str:
    """Classifica a intencao da mensagem do paciente usando o modelo treinado
    (endpoint POST /classify). Retorna a intencao e a probabilidade.

    Args:
        texto: Mensagem do paciente (1 a 4000 caracteres).
    """
    try:
        entrada = TextoPaciente(texto=texto)
    except ValidationError as exc:
        return _erro_validacao("classificar_intencao", exc)
    resp = httpx.post(
        f"{HEALTHASSIST_URL}/classify",
        json={"text": entrada.texto},
        headers=_headers(),
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    return f"intencao={data['intent']} probabilidade={data['probability']:.2f}"


@function_tool
def consultar_triagem(triagem_id: int) -> str:
    """Consulta o status de uma triagem/atendimento do paciente pelo ID
    (endpoint GET /triagens/{id}). So retorna triagens do proprio usuario.

    Args:
        triagem_id: Numero (ID) da triagem/atendimento do paciente (maior que 0).
    """
    try:
        consulta = ConsultaTriagem(triagem_id=triagem_id)
    except ValidationError as exc:
        return _erro_validacao("consultar_triagem", exc)
    triagem_id = consulta.triagem_id
    resp = httpx.get(
        f"{HEALTHASSIST_URL}/triagens/{triagem_id}",
        headers=_headers(),
        timeout=10,
    )
    if resp.status_code == 404:
        return f"Triagem {triagem_id} nao encontrada para este paciente."
    resp.raise_for_status()
    t = resp.json()
    return (
        f"Triagem {t['id']}: sintomas={', '.join(t['symptoms'])}; "
        f"resultado={t['prediction']}; recomendacao={t['recommendation']}; "
        f"criada em {t['created_at']}"
    )


INSTRUCOES = (
    "Voce e um assistente de triagem medica inicial da HealthAssist. "
    "Antes de responder qualquer pergunta de saude do paciente, SEMPRE chame primeiro "
    "a ferramenta classificar_intencao com o texto da mensagem; so depois escreva a resposta. "
    "Quando o paciente perguntar sobre um atendimento ou triagem com numero, use "
    "consultar_triagem. Lembre do que o paciente ja contou na conversa. "
    "Responda de forma acolhedora e objetiva. Nunca de diagnostico nem prescreva "
    "tratamento. Se a probabilidade da classificacao for abaixo de 0.5, diga que "
    "vai encaminhar para um atendente humano."
)


def criar_agente(tool_use_behavior: str = "run_llm_again", tool_choice: str | None = None) -> Agent:
    return Agent(
        name="Triagem HealthAssist",
        instructions=INSTRUCOES,
        tools=[classificar_intencao, consultar_triagem],
        model=OpenAIChatCompletionsModel(model=LLM_MODEL, openai_client=_llm_client),
        tool_use_behavior=tool_use_behavior,
        model_settings=ModelSettings(tool_choice=tool_choice, max_tokens=LLM_MAX_TOKENS),
    )


def mostrar_tools(result) -> list[str]:
    chamadas = []
    for item in result.new_items:
        if isinstance(item, ToolCallItem):
            nome = getattr(item.raw_item, "name", "?")
            chamadas.append(nome)
            print(f"[tool call] {nome}")
        if isinstance(item, ToolCallOutputItem):
            print(f"[tool output] {item.output}")
    return chamadas


async def cmd_conversa(mensagem: str, sessao_id: str) -> None:
    DB_SESSOES.parent.mkdir(exist_ok=True)
    session = SQLiteSession(sessao_id, str(DB_SESSOES))
    agent = criar_agente()

    print(f"Sessao: {sessao_id} (banco: {DB_SESSOES.name})")
    print(f"Paciente: {mensagem}")
    result = await Runner.run(agent, mensagem, session=session)
    mostrar_tools(result)
    print(f"Agente: {result.final_output}")


async def cmd_historico(sessao_id: str) -> None:
    session = SQLiteSession(sessao_id, str(DB_SESSOES))
    itens = await session.get_items()
    print(f"Sessao: {sessao_id} - {len(itens)} itens salvos")
    for item in itens:
        papel = item.get("role") or item.get("type")
        conteudo = item.get("content") or item.get("output") or item.get("arguments") or ""
        if isinstance(conteudo, list):
            conteudo = " ".join(c.get("text", "") for c in conteudo if isinstance(c, dict))
        print(f"- {papel}: {str(conteudo)[:150]}")


def criar_triagem_demo() -> int:
    resp = httpx.post(
        f"{HEALTHASSIST_URL}/predict",
        json={"symptoms": ["dor no joelho", "inchaco"]},
        headers=_headers(),
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()["id"]


async def rodar_caso(titulo: str, agent: Agent, mensagem: str) -> None:
    print(f"\n--- {titulo} ---")
    print(f"Paciente: {mensagem}")
    result = await Runner.run(agent, mensagem)
    chamadas = mostrar_tools(result)
    print(f"Tools chamadas: {chamadas or 'nenhuma'}")
    print(f"Saida final: {result.final_output}")


async def cmd_comparar(casos: str = "todos") -> None:
    print(f"Backend LLM: {LLM_BASE_URL} | modelo: {LLM_MODEL}")
    if casos in ("a", "todos"):
        await comparar_tool_use_behavior()
    if casos in ("b", "todos"):
        await comparar_tool_choice()


async def comparar_tool_use_behavior() -> None:
    msg_classificar = "Fiz cirurgia no joelho, qual fisioterapia ajuda na recuperacao?"
    await rodar_caso("(a1) SEM stop_on_first_tool (padrao run_llm_again)", criar_agente(), msg_classificar)
    await rodar_caso(
        "(a2) COM tool_use_behavior=stop_on_first_tool",
        criar_agente(tool_use_behavior="stop_on_first_tool"),
        msg_classificar,
    )


async def comparar_tool_choice() -> None:
    # Mensagem em que o modelo, sozinho, nao teria motivo para consultar triagem:
    # em (b1) ele nao deve chamar a tool; em (b2) o tool_choice obriga a chamada.
    # Obs.: o endpoint OpenAI-compativel do Ollama ignora tool_choice (testado:
    # ate tool_choice="none" continua gerando tool call). Para demonstrar o (b)
    # use um backend que respeita o parametro (ex.: Groq, ver docstring).
    triagem_id = criar_triagem_demo()
    print(f"\nTriagem de demonstracao criada via /predict: id={triagem_id}")
    msg = "Oi, tudo bem?"
    await rodar_caso("(b1) SEM tool_choice (modelo decide)", criar_agente(), msg)
    await rodar_caso(
        "(b2) COM tool_choice=consultar_triagem", criar_agente(tool_choice="consultar_triagem"), msg
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Agente de triagem HealthAssist - TP5")
    sub = parser.add_subparsers(dest="comando", required=True)

    p_conv = sub.add_parser("conversa")
    p_conv.add_argument("mensagem")
    p_conv.add_argument("--sessao", default="paciente_alice")

    p_hist = sub.add_parser("historico")
    p_hist.add_argument("--sessao", default="paciente_alice")

    p_comp = sub.add_parser("comparar")
    p_comp.add_argument("--casos", choices=["a", "b", "todos"], default="todos")

    args = parser.parse_args()
    if args.comando == "conversa":
        asyncio.run(cmd_conversa(args.mensagem, args.sessao))
    elif args.comando == "historico":
        asyncio.run(cmd_historico(args.sessao))
    else:
        asyncio.run(cmd_comparar(args.casos))


if __name__ == "__main__":
    main()
