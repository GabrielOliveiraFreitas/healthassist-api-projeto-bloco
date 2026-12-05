"""Carrega o classificador de intencoes treinado e expoe uma funcao simples
de classificacao, usada pela rota /classify.
"""
import hashlib
import json
import logging
from pathlib import Path

import joblib
import sklearn

logger = logging.getLogger(__name__)

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "intent_classifier.joblib"
MANIFEST_PATH = Path(__file__).resolve().parent.parent / "models" / "manifest.json"

_model = None
_manifest = None


def _load() -> None:
    """Carrega o modelo e o manifest uma unica vez, conferindo a integridade
    do arquivo (hash) e a versao do scikit-learn antes de usar.
    """
    global _model, _manifest

    if not MODEL_PATH.exists() or not MANIFEST_PATH.exists():
        logger.warning("Modelo de classificacao nao encontrado em %s", MODEL_PATH)
        return

    with open(MANIFEST_PATH, encoding="utf-8") as f:
        manifest = json.load(f)

    with open(MODEL_PATH, "rb") as f:
        file_bytes = f.read()
    sha256 = hashlib.sha256(file_bytes).hexdigest()

    if sha256 != manifest["sha256"]:
        logger.error("Hash do modelo nao bate com o manifest; modelo nao sera carregado")
        return

    if sklearn.__version__ != manifest["sklearn_version"]:
        logger.warning(
            "Versao do scikit-learn instalada (%s) difere da usada no treino (%s)",
            sklearn.__version__,
            manifest["sklearn_version"],
        )

    _model = joblib.load(MODEL_PATH)
    _manifest = manifest
    logger.info("Modelo de classificacao carregado: %s", manifest["version"])


_load()


def is_ready() -> bool:
    """Indica se o modelo foi carregado com sucesso."""
    return _model is not None


def classify_text(text: str) -> tuple[str, float]:
    """Classifica o texto e retorna (intencao prevista, probabilidade)."""
    probas = _model.predict_proba([text])[0]
    classes = _model.classes_
    best_idx = probas.argmax()
    return classes[best_idx], float(probas[best_idx])


def model_version() -> str:
    """Versao do modelo carregado (usada na resposta da rota)."""
    return _manifest["version"] if _manifest else "indisponivel"
