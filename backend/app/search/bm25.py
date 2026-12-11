import math
import re
from collections import Counter


class BM25:

    def __init__(
        self,
        documents: list[str],
        k1: float = 1.2,
        b: float = 0.75,
    ):
        self.k1 = k1
        self.b = b

        self.documents = [
            self.tokenize(doc) for doc in documents
        ]

        self.n = len(self.documents)

        self.doc_lengths = [
            len(doc) for doc in self.documents
        ]

        self.avgdl = (
            sum(self.doc_lengths) / self.n
            if self.n else 0
        )

        self.term_frequencies = [
            Counter(doc) for doc in self.documents
        ]

        # Count documents containing each term
        self.document_frequencies = Counter()

        for doc in self.documents:
            self.document_frequencies.update(set(doc))

    @staticmethod
    def tokenize(text: str) -> list[str]:
        return re.findall(r"\w+", text.lower())

    def idf(self, term: str) -> float:
        df = self.document_frequencies[term]

        return math.log1p(
            (self.n - df + 0.5) / (df + 0.5)
        )

    def score(self, query: str, doc_id: int) -> float:
        if not self.avgdl:
            return 0.0

        terms = self.tokenize(query)
        frequencies = self.term_frequencies[doc_id]
        dl = self.doc_lengths[doc_id]

        score = 0.0

        for term in terms:
            tf = frequencies[term]

            if tf == 0:
                continue

            numerator = tf * (self.k1 + 1)

            denominator = tf + self.k1 * (
                1 - self.b
                + self.b * dl / self.avgdl
            )

            score += (
                self.idf(term)
                * numerator
                / denominator
            )

        return score

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> list[tuple[int, float]]:

        results = [
            (i, self.score(query, i))
            for i in range(self.n)
        ]

        results = [
            result for result in results
            if result[1] > 0
        ]

        results.sort(
            key=lambda item: item[1],
            reverse=True,
        )

        return results[:top_k]