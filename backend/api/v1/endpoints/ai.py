import httpx
from fastapi import APIRouter, Depends

from backend.core.exceptions import BadGatewayError, ServiceUnavailableError
from backend.core.dependencies import get_current_user
from backend.schemas.ai import RecommendationRequest, RecommendationResponse
from backend.services.ai_recommendations import AIRecommendationService

router = APIRouter(prefix='/ai', tags=['AI'])

ai_service = AIRecommendationService()


@router.post('/recommendations', response_model=RecommendationResponse, dependencies=[Depends(get_current_user)],)
async def get_book_recommendations(
    payload: RecommendationRequest,
) -> RecommendationResponse:
    try:
        return await ai_service.recommend_books(payload)

    except httpx.ConnectError as exc:
        raise ServiceUnavailableError(
            'Ollama сервис не доступен. Проверьте, что ollama контейнер запущен.'
        ) from exc

    except httpx.HTTPError as exc:
        raise ServiceUnavailableError(
            'Ошибка при обращении к Ollama сервису.'
        ) from exc

    except ValueError as exc:
        raise BadGatewayError(str(exc)) from exc


@router.get('/health')
async def ai_health() -> dict:
    try:
        return await ai_service.ollama.health()

    except httpx.HTTPError as exc:
        raise ServiceUnavailableError('Ollama сервис недоступен.') from exc
