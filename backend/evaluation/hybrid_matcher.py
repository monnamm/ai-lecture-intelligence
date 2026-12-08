
import numpy as np
from sentence_transformers import SentenceTransformer

from concept_matcher import match_concept
from concept_descriptions import CONCEPT_DESCRIPTIONS


MODEL_NAME = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)


class HybridConceptMatcher:
    def __init__(self, threshold=0.60):
        self.threshold = threshold
        self.model = SentenceTransformer(MODEL_NAME)

        self.concept_ids = list(CONCEPT_DESCRIPTIONS)

        self.description_vectors = self.model.encode(
            list(CONCEPT_DESCRIPTIONS.values()),
            normalize_embeddings=True,
        )

    def match(self, phrase):
        alias_result = match_concept(phrase)

        if alias_result is not None:
            return {
                "concept_id": alias_result,
                "method": "alias",
                "score": 1.0,
            }

        phrase_vector = self.model.encode(
            [phrase],
            normalize_embeddings=True,
        )[0]

        similarities = self.description_vectors @ phrase_vector

        best_index = int(np.argmax(similarities))
        best_score = float(similarities[best_index])

        concept_id = (
            self.concept_ids[best_index]
            if best_score >= self.threshold
            else None
        )

        return {
            "concept_id": concept_id,
            "method": "embedding",
            "score": round(best_score, 4),
        }
