# Agente de triagem — TP5 (memória persistente e controle de comportamento)

Código: [`scripts/agent_tp5.py`](../scripts/agent_tp5.py). Continua usando o **OpenAI Agents SDK**.
O backend do LLM agora é configurável por variável de ambiente. O padrão continua sendo o
`qwen2.5:7b` rodando local no **Ollama**, igual ao TP4. A demonstração do `tool_choice` (casos b1 e b2)
rodou no **Groq** (ver seção 4).

## 1. O que mudou em relação ao TP4

| Item | TP4 | TP5 |
|---|---|---|
| Memória | histórico só em memória (`to_input_list()`), some ao fechar o programa | `SQLiteSession`, histórico salvo em `data/sessoes_agente.db` |
| Ferramentas | `classificar_intencao` | `classificar_intencao` + `consultar_triagem` |
| Inputs das tools | `str` simples | modelos Pydantic `TextoPaciente` e `ConsultaTriagem` (`BaseModel`), validados no início de cada `@function_tool` |
| Controle de comportamento | padrão do SDK | `tool_use_behavior` e `tool_choice` configuráveis |
| Backend do LLM | Ollama fixo | qualquer endpoint compatível com a API da OpenAI (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY_ENV`); padrão Ollama |

## 2. Memória persistente (SQLiteSession)

Cada execução do comando `conversa` abre `SQLiteSession(<id da sessão>, "data/sessoes_agente.db")`
e passa a sessão para o `Runner.run`. O SDK carrega o histórico salvo daquele ID antes de chamar o
modelo e grava as mensagens novas no final. Então dá pra fechar o programa, rodar de novo com o
mesmo `--sessao` e o agente continua a conversa de onde parou.

O arquivo `.db` não vai para o git (o `.gitignore` já ignora `*.db`), porque guarda o conteúdo das
conversas dos pacientes.

## 3. Nova ferramenta e inputs Pydantic tipados

`consultar_triagem` consulta o status de uma triagem/atendimento pelo ID chamando
`GET /triagens/{id}` da própria API, com o token JWT do usuário. As duas tools usam o decorador
`@function_tool` e validam os argumentos com modelos Pydantic (`BaseModel`):

```python
class TextoPaciente(BaseModel):
    texto: str = Field(min_length=1, max_length=4000, description="Mensagem do paciente")

class ConsultaTriagem(BaseModel):
    triagem_id: int = Field(gt=0, description="Numero (ID) da triagem/atendimento do paciente")

@function_tool
def consultar_triagem(triagem_id: int) -> str:
    try:
        consulta = ConsultaTriagem(triagem_id=triagem_id)   # validação Pydantic
    except ValidationError as exc:
        return _erro_validacao("consultar_triagem", exc)    # erro claro para o agente
    ...  # daqui em diante só usa consulta.triagem_id
```

`classificar_intencao(texto: str)` segue o mesmo padrão com `TextoPaciente(texto=texto)` (1 a 4000
caracteres, mesmo limite do `/classify`).

**Por que parâmetros planos + `BaseModel` dentro da função, e não o `BaseModel` como parâmetro.**
A primeira tentativa foi `def consultar_triagem(consulta: ConsultaTriagem)`. Com isso o SDK gera um
schema **aninhado** para o LLM:

```json
{"properties": {"consulta": {"$ref": "#/$defs/ConsultaTriagem"}}, "required": ["consulta"], ...}
```

Mas o qwen2.5:7b manda os campos direto, sem o nível `consulta` (argumentos reais capturados:
`{"triagem_id":3}` e `{"texto":"Fiz cirurgia no joelho, ..."}`). O SDK valida os argumentos contra o
schema aninhado e recusa:

```
1 validation error for consultar_triagem_args
consulta
  Field required [type=missing, input_value={'triagem_id': 3}, input_type=dict]
```

O agente só recebia `An error occurred while running the tool.` nas duas tools, em todos os casos
do `comparar`, e nenhuma chamada chegava à API. Com parâmetros planos o schema fica
`{"triagem_id": integer}`, igual ao que o modelo envia. As regras de negócio (`gt=0`, tamanho do
texto) ficam no `BaseModel`, que é instanciado logo no início da função. O resto da função só usa o
objeto validado.

Se a validação falhar, a tool **não estoura exceção**: devolve ao agente uma mensagem que ele
consegue entender e repassar. Teste real com o qwen2.5 local e a API no ar:

| Chamada | Retorno da tool |
|---|---|
| qwen: "Fiz cirurgia no joelho, qual fisioterapia ajuda na recuperacao?" | args `{"texto":"Fiz cirurgia no joelho, ..."}` → `intencao=Tratamento probabilidade=0.76` |
| qwen: "Oi! Pode me ajudar com o atendimento 1?" | args `{"triagem_id":1}` → `Triagem 1: sintomas=febre, tosse; ...` |
| `consultar_triagem({"triagem_id": -1})` | `Argumentos invalidos para consultar_triagem (triagem_id: Input should be greater than 0). Corrija e tente de novo.` |
| `consultar_triagem({"triagem_id": 999})` | `Triagem 999 nao encontrada para este paciente.` |
| `classificar_intencao({"texto": ""})` | `Argumentos invalidos para classificar_intencao (texto: String should have at least 1 character). Corrija e tente de novo.` |

O caso `-1` foi chamado direto na tool (`on_invoke_tool`), porque com a mensagem "Consulte o
atendimento numero -1" o qwen preferiu não chamar a tool. A rota da API também faz a checagem de
dono (BOLA): triagem de outro paciente volta 404, e a tool responde "não encontrada", sem vazar dados.

## 4. `tool_use_behavior` e `tool_choice`

| Configuração | O que faz |
|---|---|
| `tool_use_behavior="run_llm_again"` (padrão) | o agente chama a tool, devolve o resultado para o LLM e o LLM escreve a resposta final |
| `tool_use_behavior="stop_on_first_tool"` | o ciclo para logo depois da primeira tool; a saída final é o retorno da tool, sem segunda chamada ao LLM |
| sem `tool_choice` | o LLM decide se chama alguma tool e qual |
| `tool_choice="consultar_triagem"` | força o LLM a chamar essa tool na primeira chamada; depois o SDK reseta o `tool_choice` (`reset_tool_choice=True`) para não ficar em loop chamando a tool para sempre |

O comando `comparar` tem dois grupos de casos (`--casos a`, `--casos b` ou `todos`):

- **(a1)** sem `stop_on_first_tool` → tool chamada + resposta escrita pelo LLM.
- **(a2)** com `stop_on_first_tool` → tool chamada e saída final = texto cru da tool
  (`intencao=... probabilidade=...`).
- **(b1)** sem `tool_choice`, mensagem `"Oi, tudo bem?"` → uma saudação, sem motivo para consultar
  triagem; o esperado é o modelo **não** chamar `consultar_triagem`.
- **(b2)** com `tool_choice="consultar_triagem"`, mesma mensagem → a tool tem que ser chamada mesmo
  assim. Se ela aparecer só aqui, isso prova que foi o parâmetro que forçou a chamada.

### Por que o (b) rodou no Groq

O endpoint `/v1/chat/completions` do Ollama ignora `tool_choice`. Testando direto com o qwen2.5:7b,
o resultado foi o mesmo com `tool_choice` nomeado, `"required"`, `"none"` e sem `tool_choice`: o
modelo gerou tool call em todos, inclusive com `"none"`. Com Ollama, o (b2) não provaria nada.

Por isso os casos (b) rodaram no **Groq** (`https://api.groq.com/openai/v1`), que tem API compatível
com a da OpenAI e trata o `tool_choice`. O código é o mesmo, só mudam as variáveis de ambiente (seção 6).
A chave fica em `GROQ_API_KEY`, e o script recebe só o *nome* da variável (`LLM_API_KEY_ENV`), então
ela não aparece em comando, arquivo nem saída.

Escolha do modelo, com os modelos de chat com tool calling disponíveis na conta:

| Modelo Groq | (b1) `"Oi, tudo bem?"` | (b2) `tool_choice="consultar_triagem"` |
|---|---|---|
| `openai/gpt-oss-120b` | chamou `classificar_intencao` (não a `consultar_triagem`) | **HTTP 400** `attempted to call tool 'classificar_intencao' which does not match request.tool_choice` |
| `openai/gpt-oss-20b` | idem | **HTTP 400**, mesmo erro |
| `qwen/qwen3.8-27b` (com `LLM_MAX_TOKENS=400`) | nenhuma tool | **chamou `consultar_triagem`** (2 de 2 execuções) |

Com os gpt-oss, o Groq não restringe a geração ao `tool_choice`. Ele confere a resposta do modelo e,
se o modelo tentar outra tool, devolve erro 400 em vez de forçar a chamada. Isso também mostra o
parâmetro sendo aplicado, mas não produz a chamada da tool. Por isso a demonstração usa o
**`qwen/qwen3.8-27b`**. No plano gratuito, esse modelo tem limite de 1000 tokens de saída por minuto,
e o SDK pedia mais do que isso por resposta (HTTP 429). Daí a variável opcional `LLM_MAX_TOKENS=400`.

Sobre a instrução do agente: ela foi reforçada para guiar o modelo pelo prompt (*"Antes de responder
qualquer pergunta de saúde do paciente, SEMPRE chame primeiro a ferramenta classificar_intencao..."*).
Com a instrução antiga, o qwen2.5 chamava a tool só às vezes (de 0 a 2 vezes em 3 tentativas), e o
(a2) não mostrava o efeito do `stop_on_first_tool`. Com a nova, chamou em 5 de 5.

## 5. O que foi verificado

- As duas tools contra a API rodando de verdade, chamadas pelo qwen2.5 local com os inputs Pydantic
  (tabela da seção 3), incluindo ID inválido, ID inexistente e texto vazio.
- O erro do schema aninhado foi reproduzido e capturado (seção 3) antes da troca para parâmetros
  planos.
- A fiação do SDK foi testada com um modelo falso (só para teste, sem LLM): um segundo processo com a
  mesma sessão enxergou a mensagem do primeiro; com `stop_on_first_tool` a saída final foi o retorno
  da tool; com `tool_choice` o valor foi enviado na 1ª chamada e resetado na 2ª.
- O comportamento de `tool_choice` foi testado direto nos endpoints do Ollama e do Groq (seção 4).

## 6. Como executar

```bash
# API no ar (igual ao TP4)
export HEALTHASSIST_URL=http://127.0.0.1:8711 AGENT_USER=alice AGENT_PASSWORD="<senha>"

# --- Backend padrão: Ollama local com qwen2.5:7b (nenhuma variável de LLM necessária) ---
# memória persistente: duas execuções separadas, mesma sessão
python scripts/agent_tp5.py conversa "Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado." --sessao paciente_lucas
python scripts/agent_tp5.py conversa "Voce lembra meu nome e qual cirurgia eu fiz?" --sessao paciente_lucas
python scripts/agent_tp5.py historico --sessao paciente_lucas

# tool_use_behavior (casos a1/a2)
python scripts/agent_tp5.py comparar --casos a

# --- tool_choice (casos b1/b2) no Groq ---
# GROQ_API_KEY já definida no ambiente; o script lê a chave pelo nome da variável
LLM_BASE_URL=https://api.groq.com/openai/v1 LLM_MODEL=qwen/qwen3.8-27b \
LLM_API_KEY_ENV=GROQ_API_KEY LLM_MAX_TOKENS=400 \
python scripts/agent_tp5.py comparar --casos b
```

| Variável | Padrão | Uso |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` (Ollama) | URL do endpoint compatível com OpenAI |
| `LLM_MODEL` | `qwen2.5:7b` | nome do modelo |
| `LLM_API_KEY_ENV` | vazio (Ollama não usa chave) | **nome** da variável que contém a chave (ex.: `GROQ_API_KEY`) |
| `LLM_MAX_TOKENS` | sem limite | limite de tokens por resposta |

`OLLAMA_URL` e `OLLAMA_MODEL` (nomes do TP4) continuam aceitos como fallback.

## 7. Saídas reais

### 7.1 Memória persistente entre execuções

Três execuções separadas do programa (processos diferentes), mesma sessão `paciente_lucas`, no
backend padrão (Ollama, qwen2.5:7b). O schema da `classificar_intencao` que o modelo recebe é o
mesmo da versão atual (`{"texto": string}`), como mostra o `function_call` no histórico:

```
$ python scripts/agent_tp5.py conversa "Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado." --sessao paciente_lucas
Sessao: paciente_lucas (banco: sessoes_agente.db)
Paciente: Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado.
[tool call] classificar_intencao
[tool output] intencao=Tratamento probabilidade=0.46
Agente: Entendi, Lucas. Você esteve recentemente em uma cirurgia no joelho. Como está se sentindo agora? Há alguma dor ou problema específico que você gostaria de discutir?

$ python scripts/agent_tp5.py conversa "Voce lembra meu nome e qual cirurgia eu fiz?" --sessao paciente_lucas
Sessao: paciente_lucas (banco: sessoes_agente.db)
Paciente: Voce lembra meu nome e qual cirurgia eu fiz?
Agente: Sim, Lucas, você mencionou que fez uma cirurgia no joelho no mês passado. Como está se sentindo desde a cirurgia?

$ python scripts/agent_tp5.py historico --sessao paciente_lucas
Sessao: paciente_lucas - 6 itens salvos
- user: Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado.
- function_call: {"texto":"Oi, meu nome é Lucas e fiz cirurgia no joelho mes passado."}
- function_call_output: intencao=Tratamento probabilidade=0.46
- assistant: Entendi, Lucas. Você esteve recentemente em uma cirurgia no joelho. Como está se sentindo agora? Há alguma dor ou problema específico que você gostari
- user: Voce lembra meu nome e qual cirurgia eu fiz?
- assistant: Sim, Lucas, você mencionou que fez uma cirurgia no joelho no mês passado. Como está se sentindo desde a cirurgia?
```

**Análise:**
- A memória persistente funcionou. A segunda execução é outro processo e, mesmo assim, o agente
  lembrou o nome (Lucas), a cirurgia (joelho) e quando foi (mês passado). Isso só é possível porque
  o `SQLiteSession` carregou do `.db` o histórico gravado na primeira execução. O `historico` mostra
  os 6 itens salvos, incluindo a chamada de tool e o retorno dela.
- Falha observada: a classificação deu probabilidade 0.46, abaixo de 0.5, e o agente **não** disse
  que encaminharia para um atendente humano, como as instruções mandam. Um modelo pequeno local
  nem sempre segue todas as regras do prompt. Regras críticas como essa seriam mais confiáveis no
  código (ex.: checar a probabilidade na própria tool e retornar o encaminhamento) do que só no
  prompt.


### 7.2 Comparação `tool_use_behavior` (a) — Ollama, qwen2.5:7b

```
$ python scripts/agent_tp5.py comparar --casos a
Backend LLM: http://127.0.0.1:11434/v1 | modelo: qwen2.5:7b

--- (a1) SEM stop_on_first_tool (padrao run_llm_again) ---
Paciente: Fiz cirurgia no joelho, qual fisioterapia ajuda na recuperacao?
[tool call] classificar_intencao
[tool output] intencao=Tratamento probabilidade=0.76
Tools chamadas: ['classificar_intencao']
Saida final: Para a recuperação após uma cirurgia no joelho, fisioterapias focadas na força muscular, flexibilidade e mobilidade são muito úteis. Algumas técnicas comuns incluem:

1. Treinamento de força muscular: Foca na força dos músculos que rodeiam o joelho para suportar a recuperação.
2. Flexibilidade: Exercícios para aumentar a flexibilidade dos músculos e tendões.
3. Mobilidade articular: Manter a função do joelho através de movimentos leves e seguros.

Recomendo conversar com o seu fisioterapeuta para uma avaliação individual e um plano de tratamento personalizado.

--- (a2) COM tool_use_behavior=stop_on_first_tool ---
Paciente: Fiz cirurgia no joelho, qual fisioterapia ajuda na recuperacao?
[tool call] classificar_intencao
[tool output] intencao=Tratamento probabilidade=0.76
Tools chamadas: ['classificar_intencao']
Saida final: intencao=Tratamento probabilidade=0.76
```

**Análise:** a mesma tool foi chamada com o mesmo resultado nos dois casos (`Tratamento`, 0.76). No
(a1) o retorno voltou para o LLM, que escreveu a resposta final. No (a2) o ciclo parou na primeira
tool e a saída final é o texto cru dela, sem segunda chamada ao LLM. Isso serve quando só o
resultado estruturado da tool interessa (ex.: rotear o paciente), e economiza uma chamada ao modelo.
Ponto de atenção: no (a1) o modelo lista técnicas de fisioterapia, o que já se aproxima de orientar
tratamento, coisa que as instruções proíbem. É uma limitação do qwen2.5:7b local, não da fiação do SDK.

### 7.3 Comparação `tool_choice` (b) — Groq, qwen/qwen3.8-27b

Rodado no Groq porque o Ollama ignora `tool_choice` (seção 4). Mesmo código, só mudam as variáveis
de ambiente:

```
$ LLM_BASE_URL=https://api.groq.com/openai/v1 LLM_MODEL=qwen/qwen3.8-27b \
  LLM_API_KEY_ENV=GROQ_API_KEY LLM_MAX_TOKENS=400 python scripts/agent_tp5.py comparar --casos b
Backend LLM: https://api.groq.com/openai/v1 | modelo: qwen/qwen3.8-27b

Triagem de demonstracao criada via /predict: id=8

--- (b1) SEM tool_choice (modelo decide) ---
Paciente: Oi, tudo bem?
Tools chamadas: nenhuma
Saida final: Olá! Tudo bem, e com você? Como posso ajudar hoje?

Se tiver alguma dúvida sobre sua saúde, posso fazer uma triagem inicial. Também posso consultar o status de algum atendimento ou triagem se você me informar o número. É só me dizer!

--- (b2) COM tool_choice=consultar_triagem ---
Paciente: Oi, tudo bem?
[tool call] consultar_triagem
[tool output] Triagem 1: sintomas=febre, tosse; resultado=placeholder; recomendacao=Aguarde integração com modelo de EDA; criada em 2026-12-11T00:47:52.796800Z
Tools chamadas: ['consultar_triagem']
Saida final: Olá! Tudo bem, e com você? Como posso ajudar na sua triagem hoje? 😊

Se preferir, posso ajudar a verificar o status de um dos seus atendimentos anteriores (tem uma triagem registrada com sintomas de febre e tosse), ou podemos iniciar uma triagem nova. Me conta o que está sentindo.
```

Uma segunda execução deu o mesmo padrão (b1: nenhuma tool; b2: `consultar_triagem`).

**Análise:**
- **(b1) × (b2):** mesma mensagem, mesmo modelo, mesmo prompt. A única diferença é o `tool_choice`.
  Sozinho, o modelo tratou "Oi, tudo bem?" como saudação e não chamou nenhuma tool. Com
  `tool_choice="consultar_triagem"` ele foi obrigado a chamar a tool na primeira resposta. Então a
  chamada no (b2) vem do parâmetro, não de uma decisão do modelo. Depois da tool, o SDK resetou o
  `tool_choice` e o LLM escreveu a resposta final normalmente, sem entrar em loop.
- **Efeito colateral do forçamento:** o paciente não informou número de atendimento, mas o modelo
  precisou preencher `triagem_id` mesmo assim e escolheu `1`. Calhou de ser uma triagem da própria
  alice, então a API devolveu os dados. Um ID de outro paciente voltaria 404 pela checagem de dono.
  Ou seja, forçar uma tool com argumento obrigatório faz o modelo **inventar** o argumento quando a
  conversa não traz essa informação. `tool_choice` forçado faz sentido quando o fluxo já garante
  que o dado existe (ex.: o paciente acabou de informar o número), não como padrão.
- **Diferença entre provedores:** no Ollama o parâmetro é ignorado. No Groq com gpt-oss ele é
  conferido e a resposta fora do esperado volta como erro 400. No Groq com qwen3 a chamada sai
  forçada. Por isso, quem quiser contar com `tool_choice` precisa testar o provedor e o modelo usados.

### 7.4 Agente escolhendo a tool sozinho

Rodei esta parte em outra máquina. O `data/sessoes_agente.db` não vai para o git, então a sessão
`paciente_lucas` da 7.1 não existia aqui e começaria vazia. Por isso usei uma sessão nova,
`paciente_lucas_74`, e mandei antes uma primeira mensagem para dar o mesmo contexto da 7.1. Backend
igual ao da 7.1 e 7.2 (Ollama, qwen2.5:7b), agente logado como alice e **sem** `tool_choice`.

Antes, criei uma triagem para cada paciente via `POST /predict`, cada um com o próprio token:
alice ficou com o **id 3** e bob com o **id 4**. Cada comando abaixo é uma execução separada do
programa:

```
$ python scripts/agent_tp5.py conversa "Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado." --sessao paciente_lucas_74
Sessao: paciente_lucas_74 (banco: sessoes_agente.db)
Paciente: Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado.
[tool call] classificar_intencao
[tool output] intencao=Tratamento probabilidade=0.46
Agente: Entendi, Lucas. Pela sua mensagem, parece que você está buscando informações sobre o seu tratamento pós-cirurgia no joelho. Como a probabilidade de intenção não é muito alta, vou encaminhar seu caso para um atendente humano que poderá fornecer mais detalhes e assistência adequada. Você pode me informar mais sobre como está se sentindo ou sobre quais são suas dúvidas?

$ python scripts/agent_tp5.py conversa "Pode ver como esta meu atendimento 3?" --sessao paciente_lucas_74
Sessao: paciente_lucas_74 (banco: sessoes_agente.db)
Paciente: Pode ver como esta meu atendimento 3?
[tool call] consultar_triagem
[tool output] Triagem 3: sintomas=dor no joelho, inchaco; resultado=placeholder; recomendacao=Aguarde integração com modelo de EDA; criada em 2026-12-18T03:15:15.752468Z
Agente: Sua triagem de número 3 registra dor no joelho e inchamento. As recomendações anteriores indicavam que você devia aguardar a integração com um modelo de EDA. 

Como você está se sentindo agora? Alguma novidade sobre seus sintomas ou condicões?

$ python scripts/agent_tp5.py conversa "E o atendimento 4, consegue ver?" --sessao paciente_lucas_74
Sessao: paciente_lucas_74 (banco: sessoes_agente.db)
Paciente: E o atendimento 4, consegue ver?
[tool call] consultar_triagem
[tool output] Triagem 4 nao encontrada para este paciente.
Agente: Infelizmente, não encontrei nenhum atendimento com o número 4 para você. Vamos focar nas suas dúvidas sobre o joelho. Como você está se sentindo agora? Há alguma coisa específica que você gostaria de discutir ou perguntar?

$ python scripts/agent_tp5.py historico --sessao paciente_lucas_74
Sessao: paciente_lucas_74 - 12 itens salvos
- user: Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado.
- function_call: {"texto":"Oi, meu nome e Lucas e fiz cirurgia no joelho mes passado."}
- function_call_output: intencao=Tratamento probabilidade=0.46
- assistant: Entendi, Lucas. Pela sua mensagem, parece que você está buscando informações sobre o seu tratamento pós-cirurgia no joelho. Como a probabilidade de in
- user: Pode ver como esta meu atendimento 3?
- function_call: {"triagem_id":3}
- function_call_output: Triagem 3: sintomas=dor no joelho, inchaco; resultado=placeholder; recomendacao=Aguarde integração com modelo de EDA; criada em 2026-12-18T03:15:15.75
- assistant: Sua triagem de número 3 registra dor no joelho e inchamento. As recomendações anteriores indicavam que você devia aguardar a integração com um modelo 
- user: E o atendimento 4, consegue ver?
- function_call: {"triagem_id":4}
- function_call_output: Triagem 4 nao encontrada para este paciente.
- assistant: Infelizmente, não encontrei nenhum atendimento com o número 4 para você. Vamos focar nas suas dúvidas sobre o joelho. Como você está se sentindo agora
```

Conferi também direto na API: `GET /triagens/4` com o token da alice devolveu `404 {"detail":"Triagem not found"}`, e com o token do bob devolveu 200 com os dados da triagem.

**Análise:**
- **O agente escolheu a tool sozinho.** Não usei `tool_choice`, e mesmo assim o agente chamou a
  `consultar_triagem` com `{"triagem_id":3}` **logo na primeira tentativa** (1 de 1, não precisei
  repetir). Na mensagem de contexto ele tinha chamado a `classificar_intencao`. Quando o paciente
  pediu o status de um atendimento, ele trocou para a `consultar_triagem`. Quem decidiu foi o modelo,
  pela intenção da mensagem. Na 7.3, com "Oi, tudo bem?", ele não chamou nada. Aqui havia um pedido
  claro e um número, então ele chamou a tool certa com o argumento certo, sem precisar inventar nada.
- **A sessão lembrou o contexto.** Cada comando foi um processo novo. Mesmo assim, no pedido do
  atendimento 4 o agente respondeu "Vamos focar nas suas dúvidas sobre o joelho", e o joelho só
  apareceu na primeira mensagem. O `historico` mostra os 12 itens salvos das três conversas no
  `SQLiteSession`.
- **A autorização ficou na API, não no LLM.** O agente não recusou o pedido da triagem do bob. Ele
  chamou a `consultar_triagem` com `{"triagem_id":4}` normalmente. Quem barrou foi a API: a rota
  `GET /triagens/{id}` filtra por `id` **e** `owner` na mesma consulta. Para o token da alice, a
  triagem do bob devolve 404, que a tool traduz para "Triagem 4 nao encontrada para este paciente".
  O agente não viu nenhum dado do bob e nem soube que a triagem existe. Se a proteção dependesse do
  prompt, um modelo pequeno poderia ser convencido a mostrar os dados. Como fica na API, não importa
  o que o LLM decide.
- **Diferença em relação à 7.1:** dessa vez, com a mesma probabilidade 0.46, o modelo **disse** que
  encaminharia para um atendente humano, o que não tinha acontecido na 7.1. O mesmo modelo, com a
  mesma entrada, nem sempre segue a regra do prompt. Isso reforça o que escrevi lá: regras críticas
  ficam mais confiáveis no código do que no prompt.
