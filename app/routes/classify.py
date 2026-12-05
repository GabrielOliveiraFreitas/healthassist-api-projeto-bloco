"""Rota de classificacao de intencao do usuario, protegida por JWT."""
from fastapi import APIRouter, Depends, HTTPException, status

from app import classifier
from app.models.schemas import ClassifyRequest, ClassifyResponse
from app.security.jwt_handler import get_current_user

router = APIRouter()


@router.post(
    "/classify",
    response_model=ClassifyResponse,
    summary="Classificar a intencao de um texto",
    responses={
        401: {"description": "Token ausente, invalido ou expirado"},
        422: {"description": "Body invalido (campo ausente, extra ou texto grande demais)"},
        503: {"description": "Modelo de classificacao indisponivel"},
    },
)
async def classify(
    request: ClassifyRequest,
    current_user: str = Depends(get_current_user),
) -> ClassifyResponse:
    """Classifica o texto recebido usando o modelo treinado e retorna a
    intencao prevista com a probabilidade associada.
    """
    if not classifier.is_ready():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Modelo de classificacao indisponivel",
        )

    intent, probability = classifier.classify_text(request.text)

    return ClassifyResponse(
        intent=intent,
        probability=probability,
        model_version=classifier.model_version(),
    )
