from fastapi import Request
from fastapi import Depends

from backend.app.search.expansion_candidate_retriever import (
    ExpansionCandidateRetriever,
)
from backend.app.search.query_expansion_service import (
    QueryExpansionService,
)
from backend.app.search.query_planning_service import (
    QueryPlanningService,
)

from backend.app.search.keyword_service import (
    KeywordSearchService,
)
from backend.app.storage.search_repository import (
    SearchRepository,
)

from backend.app.search.semantic_service import (
    SemanticSearchService,
)

from backend.app.search.parallel_retriever import (
    ParallelRetriever,
)
from backend.app.search.rank_fusion import (
    ReciprocalRankFusion,
)
from backend.app.search.hybrid_service import (
    HybridSearchService,
)
from backend.app.core.config import settings
from backend.app.llm.gateway import LLMGateway
from backend.app.llm.ollama_provider import OllamaProvider
from backend.app.search.query_understanding_service import (
    QueryUnderstandingService,
)

from backend.app.cache.cache_manager import CacheManager
from backend.app.events.producer import SearchEventProducer

from backend.app.ranking.global_ranker import GlobalRanker
from backend.app.storage.ranking_repository import RankingRepository

from backend.app.ranking.affinity_builder import AffinityBuilder
from backend.app.ranking.personalized_ranker import PersonalizedRanker
from backend.app.storage.user_profile_repository import UserProfileRepository

from backend.app.events.interaction_producer import (
    InteractionEventProducer,
)

from backend.app.storage.popularity_repository import (
    PopularityRepository,
)
from backend.app.storage.similarity_repository import (
    SimilarityRepository,
)
from backend.app.storage.recommendation_repository import (
    RecommendationRepository,
)
from backend.app.recommendations.similarity_service import (
    SimilarityService,
)
from backend.app.recommendations.personalized_service import (
    PersonalizedService,
)
from backend.app.recommendations.recommendation_ranker import (
    RecommendationRanker,
)
from backend.app.llm.circuit_breaker import CircuitBreaker
from backend.app.llm.bulkhead import LLMBulkhead

# Shared across requests within the API process.
llm_circuit_breaker = CircuitBreaker(
    failure_threshold=settings.llm_circuit_failure_threshold,
    recovery_timeout=settings.llm_circuit_recovery_timeout,
)
llm_bulkhead = LLMBulkhead(
    max_concurrent=settings.llm_max_concurrent_requests,
)


def get_llm_gateway() -> LLMGateway:

    provider = OllamaProvider(
        host=settings.ollama_host,
        model=settings.ollama_model,
        timeout=min(
            settings.ollama_timeout,
            settings.ollama_search_timeout,
        ),
    )

    return LLMGateway(
        provider=provider,
        circuit_breaker=llm_circuit_breaker,
        bulkhead=llm_bulkhead,
    )
def get_popularity_repository() -> PopularityRepository:

    return PopularityRepository()


def get_similarity_service(
    request: Request,
) -> SimilarityService:

    search_repository = SearchRepository(
        request.app.state.search_client
    )

    return SimilarityService(
        similarity_repository=SimilarityRepository(
            search_repository
        ),
        popularity_repository=PopularityRepository(),
    )


def get_personalized_service() -> PersonalizedService:

    return PersonalizedService(
        profile_repository=UserProfileRepository(),
        affinity_builder=AffinityBuilder(),
        recommendation_repository=RecommendationRepository(),
        popularity_repository=PopularityRepository(),
        ranking_repository=RankingRepository(),
        ranker=RecommendationRanker(),
    )

def get_interaction_producer(
    request: Request,
) -> InteractionEventProducer | None:

    return getattr(
        request.app.state,
        "interaction_producer",
        None,
    )

def get_event_producer(
    request: Request,
) -> SearchEventProducer | None:
    return getattr(
        request.app.state,
        "event_producer",
        None,
    )

def get_cache_manager(
    request: Request,
) -> CacheManager | None:

    return getattr(
        request.app.state,
        "cache_manager",
        None,
    )

# Build query understanding dependency
def get_query_understanding_service() -> QueryUnderstandingService:

    return QueryUnderstandingService(
        get_llm_gateway()
    )

def get_hybrid_service(
    request: Request,
) -> HybridSearchService:

    keyword_service = get_keyword_service(request)

    semantic_service = get_semantic_service(request)

    retriever = ParallelRetriever(
        keyword_service=keyword_service,
        semantic_service=semantic_service,
        executor=request.app.state.search_executor,
    )

    return HybridSearchService(
    retriever=retriever,
    fusion=ReciprocalRankFusion(),
    ranking_repository=RankingRepository(),
    global_ranker=GlobalRanker(),
    profile_repository=UserProfileRepository(),
    affinity_builder=AffinityBuilder(),
    personalized_ranker=PersonalizedRanker(),
)
def get_semantic_service(
    request: Request,
) -> SemanticSearchService:

    repository = SearchRepository(
        request.app.state.search_client
    )

    return SemanticSearchService(
        repository,
        request.app.state.embedder,
    )


def get_keyword_service(
    request: Request,
) -> KeywordSearchService:

    client = request.app.state.search_client

    repository = SearchRepository(client)

    return KeywordSearchService(repository)

def get_query_planning_service(
    semantic_service: SemanticSearchService = Depends(
        get_semantic_service
    ),
) -> QueryPlanningService:

    candidate_retriever = ExpansionCandidateRetriever(
        semantic_service
    )

    expansion_service = QueryExpansionService(
        get_llm_gateway()
    )

    return QueryPlanningService(
        candidate_retriever=candidate_retriever,
        expansion_service=expansion_service,
    )