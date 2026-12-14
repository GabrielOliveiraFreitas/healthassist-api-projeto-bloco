Olá, Gabriel.

Chegamos a uma das etapas de preparação! A cada Teste de Performance (TP) você terá a oportunidade de praticar os conhecimentos adquiridos e receber feedbacks relevantes para o seu aprendizado. Este é o último TP antes da Apresentação Final. O sistema e o pentest convergem nesta entrega.

Uso de IAs: Sinal Verde 🟢
Neste trabalho, os alunos são incentivados a explorar o uso de ferramentas baseadas em IA para concluir as tarefas. Todas as fontes, incluindo ferramentas de IA, devem ser devidamente citadas. O uso de IA sem a devida citação será considerado má conduta acadêmica e estará sujeito à aplicação do código disciplinar. Observe que os resultados da IA ​​podem ser tendenciosos e imprecisos. É sua responsabilidade garantir que as informações que você usa da IA ​​sejam precisas. Aprender como usar ferramentas baseadas em IA de maneira cuidadosa e estratégica contribui para o desenvolvimento das habilidades, refinamento de seu trabalho e prepara o aluno para sua futura carreira.

Do lado do sistema, o agente recebe as capacidades finais: memória persistente entre sessões, controle fino de comportamento e ferramentas tipadas com Pydantic. Após este TP, o sistema de atendimento ao cliente estará completo — da análise exploratória do TP1 ao agente autônomo com memória de longo prazo.

Do lado do pentest, você está na etapa mais densa do engajamento. Primeiro você conclui os ataques de injeção que a etapa 6 de DR4 introduz: XSS refletido com Burp Intruder, SQL injection automatizado com SQLmap, NoSQL injection com operadores MongoDB e GraphQL injection. Depois avança para os ataques mais sofisticados — mass assignment, race conditions, SSRF e XXE com Burp Collaborator. No final, você entrega o relatório técnico completo e analisa o que o colega encontrou na sua própria API.

Objetivo da entrega
Finalizar o agente com memória persistente e controle de comportamento, concluir o pentest adversarial com injeção e ataques avançados, e produzir o relatório técnico completo. Este TP corresponde à competência integradora: Avaliar a postura de segurança da API adversária com injeção, ataques avançados, Burp Collaborator e relatório técnico de pentest.

Tarefas
Adicione memória persistente ao agente usando SQLiteSession do OpenAI Agents SDK. O agente deve lembrar o contexto da conversa entre execuções diferentes — feche e reabra o programa e o histórico deve persistir com os mesmos IDs de conversa.
Implemente uma @function_tool adicional relevante para atendimento ao cliente (exemplos: buscar histórico de pedidos por ID, consultar status de atendimento, recuperar FAQ por categoria). A ferramenta deve chamar a API FastAPI local ou uma API externa simulada via requests. Defina os inputs com modelos Pydantic tipados.
Configure o tool_use_behavior e o tool_choice no agente. Demonstre: (a) o agente encerrando o ciclo automaticamente após executar a ferramenta de classificação com stop_on_first_tool; (b) o agente forçando o uso de uma ferramenta específica com tool_choice. Documente a diferença de comportamento com e sem cada configuração.
Execute os ataques de injeção na API adversária e documente cada um:
SQL injection com SQLmap: execute SQLmap no endpoint mais promissor identificado no TP4 (priorize endpoints com parâmetros que chegam a banco de dados). Use pelo menos as flags --dbs, --level=2 e --risk=2. Documente o comando completo, o output e o resultado — vulnerável, não vulnerável ou inconclusivo (com justificativa).
NoSQL e GraphQL injection: tente operadores MongoDB ($ne, $gt, $where) em parâmetros que aceitem JSON. Se a API expuser um endpoint GraphQL, tente introspection query (__schema) e injection de fragmentos maliciosos. Documente payloads e respostas.
XSS refletido: use Burp Suite Intruder para injetar payloads XSS (<script>alert(1)</script>, "><img src=x onerror=alert(1)>) em parâmetros de entrada da API. Identifique se algum parâmetro reflete o conteúdo sem sanitização. Documente payload, endpoint e resposta HTTP.
Execute os ataques avançados na API adversária e documente cada um:
Mass assignment: use Arjun para descobrir parâmetros ocultos. Envie os campos extras no body e documente se algum foi processado pela API (ex: alterar role, is_admin, price, discount).
Business logic e race conditions: identifique fluxos de negócio na API (ex: compra, reserva, limite de uso) e tente condições de corrida com requisições paralelas via Burp Intruder. Documente o comportamento esperado versus o observado.
WAF evasion: se a API tiver WAF ou rate limiting agressivo, tente técnicas de evasão — encoding URL, fragmentação de payloads, variações de case. Documente o que foi bloqueado e o que passou.
SSRF/XXE: se a API tiver endpoints que fazem requisições a URLs externas ou processam XML, execute SSRF com URLs internas e XXE com entidades externas usando Burp Collaborator para detecção out-of-band (OOB). O log do Collaborator é a evidência exigida para esta categoria — não aceite apenas "a requisição foi feita".
Produza o relatório técnico completo do pentest adversarial com as seguintes seções obrigatórias:
Sumário executivo (1 parágrafo: o que foi testado, período, resultado geral)
Metodologia (fases: recon, exploração, pós-exploração, documentação)
Vulnerabilidades encontradas — para cada uma: nome, descrição, endpoint afetado, PoC (curl ou captura Burp), CVSS score e vetor, impacto e recomendação de mitigação
Vulnerabilidades testadas e não encontradas (confirma cobertura metodológica)
Conclusão e postura geral de segurança da API avaliada
Analise o relatório que o colega produziu sobre a sua própria API: liste as vulnerabilidades encontradas, analise a causa raiz de cada uma (por que essa vulnerabilidade existe no código?) e proponha a correção técnica específica — não genérica como "validar entradas", mas a linha de código ou lógica que precisaria mudar.
Evidências obrigatórias
Agente completo (script ou notebook) com SQLiteSession funcionando, @function_tool adicional com inputs Pydantic tipados, e demonstração de conversa com memória persistente entre sessões.
Log de ataques de injeção (seção injeção no pentest/relatorio-final.md): SQLmap com comando completo e output, NoSQL/GraphQL com payloads e respostas, XSS com payload Burp e resposta HTTP.
Relatório técnico de pentest (pentest/relatorio-final.md) com todas as seções obrigatórias, pelo menos 3 vulnerabilidades documentadas com CVSS e PoC verificável. Se SSRF ou XXE for encontrado, incluir o log do Burp Collaborator como evidência OOB.
Documento de resposta ao relatório recebido (pentest/resposta-colega.md): vulnerabilidades que o colega encontrou na sua API, causa raiz e proposta de correção técnica específica para cada uma.
Orientações de entrega
Entregue o link do repositório atualizado com a pasta pentest/ contendo relatorio-final.md e resposta-colega.md. O agente deve estar funcionando com memória persistente demonstrável. Certifique-se de que todos os ataques documentados foram realizados apenas na API do colega com autorização prévia por escrito. O prazo e o formato de entrega serão definidos pelo professor da disciplina.

Assim que terminar, salve seu trabalho em ZIP, nomeando o arquivo conforme a regra “nome_sobrenome_PB_TP5.ZIP” e poste como resposta a este TP.