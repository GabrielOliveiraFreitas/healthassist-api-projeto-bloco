# Agente autônomo de triagem — TP4

Agente construído com o **OpenAI Agents SDK** (`Agent` + `Runner` + `@function_tool`),
usando um modelo rodando **local via Ollama** como motor (LLM) — a SDK é só a
biblioteca para montar agente/tool/execução, e ela aceita qualquer backend
compatível com a API da OpenAI, não exige o modelo hospedado da OpenAI.
Código: [`scripts/agent_triagem.py`](../scripts/agent_triagem.py).

## 1. Arquitetura

- **Agent** (`Triagem HealthAssist`) — instruções de atendimento ao paciente: sempre
  usa a ferramenta de classificação antes de responder, não dá diagnóstico nem
  prescreve, e avisa que vai encaminhar para um atendente humano quando a
  probabilidade retornada for baixa.
- **@function_tool `classificar_intencao(texto)`** — chama o endpoint `POST /classify`
  da própria HealthAssist API (autenticado por **JWT Bearer**, token obtido via
  `/auth/token`) e devolve a intenção prevista + a probabilidade. É a ponte entre o
  agente e o modelo treinado (TF-IDF + LogisticRegression).
- **Runner.run** — executa o ciclo do agente turno a turno, repassando o histórico
  entre turnos via `result.to_input_list()`.

```
Paciente -> Agent (LLM) -> tool classificar_intencao -> POST /classify (JWT) -> modelo TF-IDF+LogReg
                  ^_______________________ resposta ao paciente _______________________|
```

## 2. O que foi verificado

- O `Agent`, a `@function_tool` e o `OpenAIChatCompletionsModel` apontando para o
  Ollama são criados sem erro pelo SDK.
- A lógica da ferramenta (login em `/auth/token` + chamada a `POST /classify` com o
  token) foi testada contra a API rodando de verdade, e retornou classificações
  corretas (ex.: `"qual especialista devo procurar para dor no joelho?"` →
  `Escolha de profissionais de saúde`, probabilidade 0.99).
- A conversa completa de 3 turnos foi executada de verdade (Ollama local,
  modelo `qwen2.5:7b`) — saída na seção 3.

## 3. Como executar

```bash
# 1. instalar o Ollama e baixar um modelo leve
ollama pull qwen2.5:7b

# 2. subir a API com o modelo treinado
export SECRET_KEY="<32+ chars>"; export DATABASE_URL="sqlite:///./healthassist.db"
export SEED_ALICE_PASSWORD="<senha>"; python -m scripts.seed
uvicorn app.main:app --port 8711 &

# 3. rodar o agente
export AGENT_USER=alice AGENT_PASSWORD="<senha>" HEALTHASSIST_URL=http://127.0.0.1:8711
export OLLAMA_MODEL=qwen2.5:7b
python scripts/agent_triagem.py
```

### Saída real (3 turnos, Ollama `qwen2.5:7b`)

```
=== Turno 1 ===
Paciente: Oi, fiz uma cirurgia no joelho mes passado. Qual fisioterapia ajuda na recuperacao?
Agente: Entendi, sua intenção é saber sobre fisioterapia para a recuperação pós-cirurgia no joelho. Existem várias técnicas que podem auxiliar na recuperação, como alongamentos, fortalecimento muscular, e atividades de condicionamento.

O fisioterapeuta irá avaliar sua condição individualmente para criar um plano de tratamento personalizado. É importante seguir as orientações dele para evitar complicações e garantir uma recuperação mais eficiente. Você já tem um fisioterapeuta indicado pelo seu médico cirurgião?

Caso não, posso ajudar a encontrar um profissional qualificado na sua região.

=== Turno 2 ===
Paciente: E qual especialista eu procuro para acompanhar essa recuperacao?
Agente: Para a recuperação pós-cirurgia no joelho, você deverá seguir as orientações do fisioterapeuta. Ele é especializado em desenvolver programas de tratamento que ajudam na recuperação e na recuperação funcional do joelho.

Além disso, é importante manter um acompanhamento regular com o ortopedista ou o cirurgião que realizou a intervenção, para que ele possa monitorar seu progresso e ajustar o tratamento conforme necessário.

Se você ainda não está acompanhando um profissional, posso ajudar a encontrar uma boa opção na sua área. Você gostaria que eu procure por um profissional para você?

=== Turno 3 ===
Paciente: Entendi. Isso que eu tenho e contagioso para outras pessoas?
Agente: Entendo sua preocupação. A cirurgia no joelho em si não é uma condição contagiosa. No entanto, se você está se referindo a alguma infecção pós-cirurgia, é importante seguir as orientações do seu médico para evitar a disseminação de qualquer microrganismo que possa ser potencialmente contagioso.

Se você tem dúvidas sobre a segurança em relação a contágio, é melhor consultar diretamente o seu médico cirurgião ou a equipe de enfermagem que está cuidando de você. Eles podem fornecer orientações específicas sobre quais medidas de precaução devem ser tomadas.

Você gostaria de mais informações sobre como prevenir contaminações após a cirurgia ou alguma outra dúvida?
```

O agente respeitou as instruções (não deu diagnóstico, não prescreveu tratamento,
orientou buscar fisioterapeuta/ortopedista) ao longo dos 3 turnos, mantendo o
contexto da conversa (recuperação pós-cirurgia de joelho) entre turnos.

## 4. Observações

- A ferramenta usa o `/classify` **autenticado** (JWT): o agente obtém um token via
  `/auth/token` no início e o reutiliza — mesma postura de segurança do resto da API.
- O `instructions` do agente pede explicitamente para não diagnosticar nem
  prescrever, e para escalar para humano quando a probabilidade for baixa — isso é
  checado pelo próprio LLM a cada resposta, não por código.
