"""TP4 - Agente autonomo de triagem (OpenAI Agents SDK + Ollama local).

Cria um Agent que conversa com o paciente e usa uma @function_tool para
chamar o endpoint POST /classify da propria HealthAssist API (autenticado
por JWT), e roda o ciclo com Runner.run.

O "motor" (LLM) por tras do Agent e um modelo rodando local via Ollama,
nao o modelo hospedado da OpenAI - a OpenAI Agents SDK e so a biblioteca
usada para montar o Agent/tool/Runner, ela aceita qualquer backend
compativel com a API da OpenAI.

Como executar:
    # 1. instalar e subir o Ollama com um modelo leve
    ollama pull qwen2.5:7b

    # 2. subir a API HealthAssist (uvicorn app.main:app) com o usuario
    #    AGENT_USER ja existente (ver scripts/seed.py)

    # 3. rodar o agente
    export HEALTHASSIST_URL="http://127.0.0.1:8711"
    export AGENT_USER="alice"
    export AGENT_PASSWORD="senhaAlice123"
    export OLLAMA_MODEL="qwen2.5:7b"
    python agent_triagem.py
"""
import asyncio
import os

import httpx
from agents import (
    Agent,
    OpenAIChatCompletionsModel,
    Runner,
    ToolCallItem,
    ToolCallOutputItem,
    function_tool,
    set_tracing_disabled,
)
from openai import AsyncOpenAI

HEALTHASSIST_URL = os.getenv("HEALTHASSIST_URL", "http://127.0.0.1:8711")
AGENT_USER = os.getenv("AGENT_USER", "alice")
AGENT_PASSWORD = os.getenv("AGENT_PASSWORD", "")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/v1")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# o Ollama nao usa chave de verdade, mas a biblioteca exige que o campo
# nao venha vazio
_ollama_client = AsyncOpenAI(base_url=OLLAMA_URL, api_key="ollama")

# tracing manda eventos para o dashboard da OpenAI; como nao estamos
# usando a OpenAI, desligamos para nao dar erro de rede/chave
set_tracing_disabled(True)

_token_cache: dict[str, str] = {}


def _get_token() -> str:
    """Pega um token JWT fazendo login na propria API (uma vez, cacheado)."""
    if "token" not in _token_cache:
        resp = httpx.post(
            f"{HEALTHASSIST_URL}/auth/token",
            json={"username": AGENT_USER, "password": AGENT_PASSWORD},
            timeout=10,
        )
        resp.raise_for_status()
        _token_cache["token"] = resp.json()["access_token"]
    return _token_cache["token"]


@function_tool
def classificar_intencao(texto: str) -> str:
    """Classifica a intencao do paciente chamando o endpoint /classify da API,
    que usa o modelo treinado (TF-IDF + LogisticRegression). Retorna a
    intencao prevista e a probabilidade.
    """
    token = _get_token()
    resp = httpx.post(
        f"{HEALTHASSIST_URL}/classify",
        json={"text": texto},
        headers={"Authorization": f"Bearer {token}"},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    return f"intencao={data['intent']} probabilidade={data['probability']:.2f}"


agent = Agent(
    name="Triagem HealthAssist",
    instructions=(
        "Voce e um assistente de triagem medica inicial. Sempre use a ferramenta "
        "classificar_intencao para entender a intencao do paciente antes de responder. "
        "Responda de forma acolhedora e objetiva. Nunca de diagnostico nem prescreva "
        "tratamento. Se a probabilidade retornada pela ferramenta for baixa (abaixo de "
        "0.5), diga que vai encaminhar para um atendente humano."
    ),
    tools=[classificar_intencao],
    model=OpenAIChatCompletionsModel(model=OLLAMA_MODEL, openai_client=_ollama_client),
)


async def main() -> None:
    conversa = [
        "Oi, fiz uma cirurgia no joelho mes passado. Qual fisioterapia ajuda na recuperacao?",
        "E qual especialista eu procuro para acompanhar essa recuperacao?",
        "Entendi. Isso que eu tenho e contagioso para outras pessoas?",
    ]

    history = []
    for turno, mensagem in enumerate(conversa, start=1):
        print(f"\n=== Turno {turno} ===")
        print(f"Paciente: {mensagem}")
        history.append({"role": "user", "content": mensagem})
        result = await Runner.run(agent, history)

        for item in result.new_items:
            if isinstance(item, ToolCallItem):
                print("[tool call] classificar_intencao chamada pelo agente")
            if isinstance(item, ToolCallOutputItem):
                print(f"[tool output] {item.output}")

        print(f"Agente: {result.final_output}")
        history = result.to_input_list()


if __name__ == "__main__":
    asyncio.run(main())
