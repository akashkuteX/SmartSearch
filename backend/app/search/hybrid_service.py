import logging
from math import ceil
from time import perf_counter

from backend.app.models.search import (
    SearchRequest,
    SearchResponse,
    SearchHit,
)
from backend.app.search.parallel_retriever import (
    ParallelRetriever,
    CANDIDATE_LIMIT,
)
from backend.app.search.rank_fusion import (
    ReciprocalRankFusion,
)
from backend.app.ranking.global_ranker import GlobalRanker
from backend.app.storage.ranking_repository import RankingRepository


logger = logging.getLogger(__name__)

HYBRID_CANDIDATE_LIMIT = CANDIDATE_LIMIT * 2


class HybridSearchService:

    def __init__(
        self,
        retriever: ParallelRetriever,
        fusion: ReciprocalRankFusion,
        ranking_repository: RankingRepository | None = None,
        global_ranker: GlobalRanker | None = None,
    ):
        self.retriever = retriever
        self.fusion = fusion
        self.ranking_repository = ranking_repository
        self.global_ranker = global_ranker

    def search(
        self,
        request: SearchRequest,
    ) -> SearchResponse:

        start = perf_counter()
        query = request.query.strip()

        if not query:
            raise ValueError(
                "Hybrid search requires a query"
            )

        offset = (request.page - 1) * request.page_size

        if offset >= HYBRID_CANDIDATE_LIMIT:
            raise ValueError(
                "Requested page exceeds hybrid candidate limit"
            )

        # Retrieve both candidate lists
        retrieval = self.retriever.retrieve(request)

        keyword_hits = (
            retrieval.keyword.results
            if retrieval.keyword is not None
            else []
        )

        semantic_hits = (
            retrieval.semantic.results
            if retrieval.semantic is not None
            else []
        )

        mode = "hybrid"

        if retrieval.keyword is None:
            mode = "semantic"

        elif retrieval.semantic is None:
            mode = "keyword"

        # Map product IDs to product information
        products = {}

        for hit in keyword_hits + semantic_hits:
            products.setdefault(
                str(hit.product_id), hit
            )

        rankings = [
            [str(hit.product_id) for hit in keyword_hits],
            [str(hit.product_id) for hit in semantic_hits],
        ]

        fused = self.fusion.fuse(rankings)

        results = [
            products[product_id].model_copy(
                update={"score": score}
            )
            for product_id, score in fused
        ]

        # Apply global ranking before pagination
        if request.sort_by == "relevance":
            results = self.apply_global_ranking(
                query, results
            )

        results = self.sort_results(
            results, request.sort_by
        )

        total = len(results)

        page_results = results[
            offset:offset + request.page_size
        ]

        return SearchResponse(
            query=query,
            results=page_results,
            total=total,
            page=request.page,
            page_size=request.page_size,
            total_pages=ceil(total / request.page_size),
            took_ms=round(
                (perf_counter() - start) * 1000
            ),
            mode=mode,
            degraded=retrieval.degraded,
        )

    def apply_global_ranking(
        self,
        query: str,
        results: list[SearchHit],
    ) -> list[SearchHit]:

        if (
            not results
            or self.ranking_repository is None
            or self.global_ranker is None
        ):
            return results

        intent = self.global_ranker.intent_ranker.understand(
            query
        )

        # Avoid unnecessary database calls
        if intent.product_type is None:
            return results

        start = perf_counter()

        try:
            metadata = self.ranking_repository.get_metadata(
                [hit.product_id for hit in results]
            )

            # Preserve baseline ranking when metadata is unavailable
            if not metadata:
                return results

            ranked = self.global_ranker.rank(
                query=query,
                hits=results,
                metadata=metadata,
            )

            logger.info(
                "Global ranking completed: candidates=%d "
                "metadata=%d latency_ms=%.2f",
                len(results),
                len(metadata),
                (perf_counter() - start) * 1000,
            )

            return ranked

        except Exception:
            logger.exception(
                "Global ranking failed; preserving RRF results"
            )

            return results

    @staticmethod
    def sort_results(
        results: list[SearchHit],
        sort_by: str,
    ) -> list[SearchHit]:

        if sort_by == "price_asc":
            return sorted(
                results,
                key=lambda hit: (
                    hit.price,
                    str(hit.product_id),
                ),
            )

        if sort_by == "price_desc":
            return sorted(
                results,
                key=lambda hit: (
                    -hit.price,
                    str(hit.product_id),
                ),
            )

        if sort_by == "rating":
            return sorted(
                results,
                key=lambda hit: (
                    hit.rating is None,
                    -(hit.rating or 0),
                    str(hit.product_id),
                ),
            )

        return results