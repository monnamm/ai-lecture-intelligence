
import numpy as np
from sentence_transformers import SentenceTransformer

from concept_matcher import CONCEPT_ALIASES, match_concept


MODEL_NAME = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)


class EmbeddingConceptMatcher:
    def __init__(self, threshold=0.65):
        self.model = SentenceTransformer(MODEL_NAME)
        self.threshold = threshold

        self.concept_ids = []
        self.aliases = []

        for concept_id, names in CONCEPT_ALIASES.items():
            for name in names:
                self.concept_ids.append(concept_id)
                self.aliases.append(name)

        self.alias_embeddings = self.model.encode(
            self.aliases,
            normalize_embeddings=True,
        )

    def match(self, phrase):
        exact_match = match_concept(phrase)

        if exact_match is not None:
            return {
                "concept_id": exact_match,
                "method": "alias",
                "score": 1.0,
            }

        phrase_embedding = self.model.encode(
            [phrase],
            normalize_embeddings=True,
        )[0]

        similarities = self.alias_embeddings @ phrase_embedding

        best_index = int(np.argmax(similarities))
        best_score = float(similarities[best_index])

        if best_score < self.threshold:
            return {
                "concept_id": None,
                "method": "embedding",
                "score": round(best_score, 4),
            }

        return {
            "concept_id": self.concept_ids[best_index],
            "method": "embedding",
            "score": round(best_score, 4),
        }
