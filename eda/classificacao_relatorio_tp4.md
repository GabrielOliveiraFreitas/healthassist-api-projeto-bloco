# Classificação de intenções (question_type) — TP4

## 1. Pergunta de modelagem

Dado o texto de uma pergunta médica em português (coluna `question`), qual é a
intenção do usuário (coluna `question_type`)? Classificação multiclasse com 7 classes,
usando o dataset MedPT (`medpt_amostra.csv`, 5000 linhas, 1646 perguntas únicas).

## 2. Pipeline

- **Vetorização**: `TfidfVectorizer` com `lowercase=True`, `strip_accents="unicode"`,
  `token_pattern=r"[a-zA-Z]{2,}"` e `sublinear_tf=True`.
- **Classificador**: `LogisticRegression` com `class_weight="balanced"` (o dataset é
  bem desbalanceado — Tratamento e Diagnóstico somam ~77% das linhas).
- **Split sem vazamento**: `GroupShuffleSplit` agrupado por `question` (75/25) —
  treino=3793, teste=1207. A mesma pergunta nunca aparece em treino e teste.
- **Validação cruzada**: `StratifiedGroupKFold(n_splits=4)` dentro do `GridSearchCV`.

## 3. GridSearchCV

| Hiperparâmetro | Valores testados | Melhor |
|---|---|---|
| `tfidf__ngram_range` | (1,1), (1,2), (1,3) | (1, 1) |
| `clf__C` | 0.1, 1.0, 10.0 | 1.0 |

Melhor F1-macro na validação cruzada: **0.450**.

## 4. Resultado no teste e comparação com baseline

| Modelo | F1-macro | Acurácia |
|---|---:|---:|
| Baseline (`DummyClassifier` most_frequent) | 0.085 | 0.421 |
| **TF-IDF + LogisticRegression** | **0.509** | **0.727** |

Ganho de **0.424** em F1-macro sobre a baseline. A acurácia da baseline (0.421) parece
razoável só porque a classe majoritária (Tratamento) é grande — o F1-macro mostra que
ela na prática não acerta nada fora dessa classe.

## 5. Métricas por classe (conjunto de teste)

| Classe | Precisão | Recall | F1 | Suporte |
|---|---:|---:|---:|---:|
| Anatomia e fisiologia | 0.09 | 0.09 | 0.09 | 22 |
| Diagnóstico | 0.72 | 0.83 | 0.77 | 407 |
| Epidemiologia | 0.46 | 0.47 | 0.47 | 79 |
| Escolha de profissionais de saúde | 0.81 | 0.73 | 0.77 | 86 |
| Estilo de vida saudável | 0.90 | 0.39 | 0.55 | 89 |
| Outros | 0.12 | 0.12 | 0.12 | 16 |
| Tratamento | 0.80 | 0.79 | 0.79 | 508 |

## 6. Matriz de confusão

Ver `matriz_confusao_tp4.png`. A maior parte da confusão ocorre entre Tratamento e
Diagnóstico (classes grandes e semanticamente próximas) e nas classes minoritárias.

## 7. Limitações

- Classes com poucos exemplos (Anatomia e fisiologia, Outros) têm F1 muito baixo —
  são 22 e 16 exemplos no teste, pouco para o modelo aprender um padrão estável.
- TF-IDF não entende sinônimos nem contexto, só presença/frequência de palavras.
- A fronteira entre Tratamento, Diagnóstico e Outros é um pouco subjetiva no próprio
  rótulo original do dataset.

## 8. Contrato do modelo serializado

- `models/intent_classifier.joblib`: `Pipeline` scikit-learn (`predict`/`predict_proba`
  aceitam `list[str]`).
- `models/manifest.json`: metadados com sha256 do arquivo, versão do scikit-learn,
  hiperparâmetros e métricas — conferidos em `app/classifier.py` antes de carregar o
  modelo, para a API recusar um arquivo corrompido ou de versão incompatível.
