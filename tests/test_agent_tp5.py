"""Testes das tools do agente do TP5 (sem LLM e sem rede: o httpx e simulado)."""

import asyncio
import json

import pytest
from agents.tool_context import ToolContext
from pydantic import ValidationError

from scripts import agent_tp5


class RespostaFalsa:
    def __init__(self, status_code, dados=None):
        self.status_code = status_code
        self._dados = dados or {}

    def json(self):
        return self._dados

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


@pytest.fixture(autouse=True)
def sem_login(monkeypatch):
    monkeypatch.setattr(agent_tp5, "_get_token", lambda: "token-falso")


def chamar_tool(tool, args):
    ctx = ToolContext(context=None, tool_name=tool.name, tool_call_id="t1", tool_arguments=json.dumps(args))
    return asyncio.run(tool.on_invoke_tool(ctx, json.dumps(args)))


def test_modelos_pydantic_validam_inputs():
    with pytest.raises(ValidationError):
        agent_tp5.ConsultaTriagem(triagem_id=0)
    with pytest.raises(ValidationError):
        agent_tp5.TextoPaciente(texto="")
    assert agent_tp5.ConsultaTriagem(triagem_id=3).triagem_id == 3


def test_consultar_triagem_id_invalido_nao_chama_api(monkeypatch):
    def nao_deve_chamar(*args, **kwargs):
        raise AssertionError("a API nao deveria ser chamada")

    monkeypatch.setattr(agent_tp5.httpx, "get", nao_deve_chamar)
    saida = chamar_tool(agent_tp5.consultar_triagem, {"triagem_id": -1})
    assert "Argumentos invalidos para consultar_triagem" in saida


def test_consultar_triagem_nao_encontrada(monkeypatch):
    monkeypatch.setattr(agent_tp5.httpx, "get", lambda *a, **k: RespostaFalsa(404))
    saida = chamar_tool(agent_tp5.consultar_triagem, {"triagem_id": 999})
    assert saida == "Triagem 999 nao encontrada para este paciente."


def test_consultar_triagem_sucesso_envia_token(monkeypatch):
    chamadas = {}

    def get_falso(url, headers, timeout):
        chamadas["url"] = url
        chamadas["headers"] = headers
        return RespostaFalsa(200, {
            "id": 3, "symptoms": ["dor no joelho"], "prediction": "placeholder",
            "recommendation": "aguarde", "created_at": "2026-12-10T00:00:00Z",
        })

    monkeypatch.setattr(agent_tp5.httpx, "get", get_falso)
    saida = chamar_tool(agent_tp5.consultar_triagem, {"triagem_id": 3})
    assert chamadas["url"].endswith("/triagens/3")
    assert chamadas["headers"] == {"Authorization": "Bearer token-falso"}
    assert saida.startswith("Triagem 3: sintomas=dor no joelho")


def test_classificar_intencao_texto_vazio(monkeypatch):
    monkeypatch.setattr(agent_tp5.httpx, "post", lambda *a, **k: pytest.fail("nao deveria chamar"))
    saida = chamar_tool(agent_tp5.classificar_intencao, {"texto": ""})
    assert "Argumentos invalidos para classificar_intencao" in saida


def test_classificar_intencao_sucesso(monkeypatch):
    monkeypatch.setattr(
        agent_tp5.httpx, "post",
        lambda *a, **k: RespostaFalsa(200, {"intent": "Tratamento", "probability": 0.76}),
    )
    saida = chamar_tool(agent_tp5.classificar_intencao, {"texto": "qual fisioterapia ajuda?"})
    assert saida == "intencao=Tratamento probabilidade=0.76"


def test_agente_tem_as_duas_tools_e_aceita_configuracoes():
    agente = agent_tp5.criar_agente(tool_use_behavior="stop_on_first_tool", tool_choice="consultar_triagem")
    assert [t.name for t in agente.tools] == ["classificar_intencao", "consultar_triagem"]
    assert agente.tool_use_behavior == "stop_on_first_tool"
    assert agente.model_settings.tool_choice == "consultar_triagem"
