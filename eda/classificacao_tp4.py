"""TP4 - Classificador de intencoes (question_type) do dataset MedPT.

Treina um pipeline TF-IDF + LogisticRegression para prever a coluna
question_type a partir do texto da pergunta (coluna question).
"""
import hashlib
import json

import joblib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import (
    GridSearchCV,
    GroupShuffleSplit,
    StratifiedGroupKFold,
)
from sklearn.pipeline import Pipeline

df = pd.read_csv("medpt_amostra.csv")

X = df["question"]
y = df["question_type"]
groups = df["question"]

print("Linhas:", len(df), "| perguntas unicas:", df["question"].nunique())
print(y.value_counts())

# Split 75/25 agrupado por pergunta, para a mesma pergunta nao aparecer
# ao mesmo tempo em treino e teste (ela se repete porque tem varias respostas).
splitter = GroupShuffleSplit(test_size=0.25, random_state=42)
train_idx, test_idx = next(splitter.split(X, y, groups=groups))
X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
groups_train = groups.iloc[train_idx]

print("\nTreino:", len(X_train), "| Teste:", len(X_test))

# --- Baseline: sempre prever a classe mais frequente ---
baseline = DummyClassifier(strategy="most_frequent")
baseline.fit(X_train, y_train)
baseline_pred = baseline.predict(X_test)
baseline_f1 = f1_score(y_test, baseline_pred, average="macro")
baseline_acc = accuracy_score(y_test, baseline_pred)
print(f"\nBaseline -> F1-macro: {baseline_f1:.3f} | Acuracia: {baseline_acc:.3f}")

# --- Pipeline principal ---
pipeline = Pipeline([
    ("tfidf", TfidfVectorizer(
        lowercase=True,
        strip_accents="unicode",
        token_pattern=r"[a-zA-Z]{2,}",
        sublinear_tf=True,
    )),
    ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
])

# --- GridSearchCV: 2 hiperparametros, 3 valores cada ---
param_grid = {
    "tfidf__ngram_range": [(1, 1), (1, 2), (1, 3)],
    "clf__C": [0.1, 1.0, 10.0],
}
cv = StratifiedGroupKFold(n_splits=4)
grid = GridSearchCV(pipeline, param_grid, scoring="f1_macro", cv=cv, n_jobs=-1)
grid.fit(X_train, y_train, groups=groups_train)

print("\nMelhores parametros:", grid.best_params_)
print(f"Melhor F1-macro (validacao cruzada): {grid.best_score_:.3f}")

best_model = grid.best_estimator_
y_pred = best_model.predict(X_test)

f1_macro = f1_score(y_test, y_pred, average="macro")
acc = accuracy_score(y_test, y_pred)
print(f"\nTeste -> F1-macro: {f1_macro:.3f} | Acuracia: {acc:.3f}")
print(f"Ganho sobre a baseline (F1-macro): {f1_macro - baseline_f1:.3f}")

print("\nRelatorio por classe:")
print(classification_report(y_test, y_pred))

# --- Matriz de confusao ---
labels = sorted(y.unique())
cm = confusion_matrix(y_test, y_pred, labels=labels)
plt.figure(figsize=(9, 7))
sns.heatmap(cm, annot=True, fmt="d", xticklabels=labels, yticklabels=labels, cmap="Blues")
plt.xlabel("Predito")
plt.ylabel("Real")
plt.title("Matriz de confusao - classificador de intencoes")
plt.xticks(rotation=45, ha="right")
plt.tight_layout()
plt.savefig("matriz_confusao_tp4.png")
plt.close()

# --- Salvar modelo + manifest ---
joblib.dump(best_model, "intent_classifier.joblib")

with open("intent_classifier.joblib", "rb") as f:
    sha256 = hashlib.sha256(f.read()).hexdigest()

manifest = {
    "version": "healthassist-intents-tp4-lucas-v1",
    "sha256": sha256,
    "sklearn_version": sklearn.__version__,
    "classes": list(best_model.classes_),
    "best_params": grid.best_params_,
    "metrics": {
        "f1_macro": round(f1_macro, 4),
        "accuracy": round(acc, 4),
        "baseline_f1_macro": round(baseline_f1, 4),
        "baseline_accuracy": round(baseline_acc, 4),
    },
    "n_train": len(X_train),
    "n_test": len(X_test),
    "language": "pt",
}
with open("manifest.json", "w", encoding="utf-8") as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)

print("\nModelo salvo em intent_classifier.joblib")
print("Manifest salvo em manifest.json")
