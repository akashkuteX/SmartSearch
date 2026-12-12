from backend.app.models.search import SearchRequest


class QueryBuilder:

    @staticmethod
    def build_filters(request: SearchRequest) -> list[dict]:
        filters = request.filters

        clauses = [
            {"term": {"currency": filters.currency}}
        ]

        # Apply price constraints
        price_range = {}

        if filters.min_price is not None:
            price_range["gte"] = float(filters.min_price)

        if filters.max_price is not None:
            price_range["lte"] = float(filters.max_price)

        if price_range:
            clauses.append({
                "range": {"price": price_range}
            })

        if filters.brand:
            clauses.append({
                "term": {"brand": filters.brand}
            })

        if filters.category_id:
            clauses.append({
                "term": {
                    "category_id": str(filters.category_id)
                }
            })

        if filters.in_stock:
            clauses.append({
                "range": {"stock": {"gt": 0}}
            })

        if filters.min_rating is not None:
            clauses.append({
                "range": {
                    "rating": {"gte": filters.min_rating}
                }
            })

        return clauses

    @staticmethod
    def build_sort(sort_by: str) -> list[dict]:
        options = {
            "relevance": [
                {"_score": "desc"},
            ],
            "price_asc": [
                {"price": "asc"},
            ],
            "price_desc": [
                {"price": "desc"},
            ],
            "rating": [
                {"rating": {
                    "order": "desc",
                    "missing": "_last",
                }},
            ],
        }

        # Break ties using a stable product identifier
        return options[sort_by] + [
            {"product_id": "asc"}
        ]

    @classmethod
    def build(cls, request: SearchRequest) -> dict:
        query = request.query.strip()

        bool_query = {
            "filter": cls.build_filters(request)
        }

        if query:
            # Retrieve products matching query terms
            bool_query["must"] = [
                {
                    "multi_match": {
                        "query": query,
                        "fields": [
                            "title^3",
                            "description",
                        ],
                        "type": "best_fields",
                        "operator": "or",
                    }
                }
            ]

            # Reward exact phrase matches
            bool_query["should"] = [
                {
                    "match_phrase": {
                        "title": {
                            "query": query,
                            "boost": 2,
                        }
                    }
                }
            ]

            bool_query["minimum_should_match"] = 0

        else:
            bool_query["must"] = [
                {"match_all": {}}
            ]

        return {
            "query": {"bool": bool_query},
            "from": (request.page - 1) * request.page_size,
            "size": request.page_size,
            "sort": cls.build_sort(request.sort_by),
            "track_total_hits": True,
            "track_scores": True,
        }