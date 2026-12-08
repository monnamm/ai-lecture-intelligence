
import os
from copy import deepcopy

from lecture_topic_grouper import (
    build_concept_index,
)

from lecture_topic_grouper_experimental import (
    discover_experimental_topics,
)


DEFAULT_CONFIGURATION = "v3_timestamp_hidden"

PRODUCTION_CONFIGURATIONS = (
    "v1_baseline",
    "v3_timestamp_hidden",
)

CONFIGURATION_ENV_VAR = "TOPIC_GROUPING_CONFIGURATION"


class ProductionGroupingError(RuntimeError):
    """Production topic grouping failed."""


class ConceptIntegrityError(ProductionGroupingError):
    """The reconstructed grouping changed concept records."""


def resolve_production_configuration(
    configuration: str | None = None,
) -> str:

    if configuration is None:
        configuration = os.getenv(
            CONFIGURATION_ENV_VAR,
            DEFAULT_CONFIGURATION,
        )

    if configuration not in PRODUCTION_CONFIGURATIONS:
        raise ValueError(
            f"Unsupported production configuration: "
            f"{configuration}"
        )

    return configuration


def validate_concept_integrity(
    result: dict,
    concept_index: dict,
) -> dict:

    observed = {}

    sections = result.get("sections")

    if not isinstance(sections, list):
        raise ConceptIntegrityError(
            "Grouping sections must be a list."
        )

    if result.get("section_count") != len(sections):
        raise ConceptIntegrityError(
            "Section count does not reconcile."
        )

    for section in sections:

        if not isinstance(section, dict):
            raise ConceptIntegrityError(
                "Invalid section record."
            )

        concepts = section.get("concepts")

        if not isinstance(concepts, list) or not concepts:
            raise ConceptIntegrityError(
                "Invalid or empty concept section."
            )

        if section.get("concept_count") != len(concepts):
            raise ConceptIntegrityError(
                "Section concept count does not reconcile."
            )

        for concept in concepts:

            if not isinstance(concept, dict):
                raise ConceptIntegrityError(
                    "Invalid concept record."
                )

            concept_id = concept.get("concept_id")

            if not isinstance(concept_id, str):
                raise ConceptIntegrityError(
                    "Missing or invalid concept identifier."
                )

            if concept_id in observed:
                raise ConceptIntegrityError(
                    f"Duplicate concept: {concept_id}"
                )

            observed[concept_id] = concept

    expected_ids = set(concept_index)
    observed_ids = set(observed)

    missing_ids = expected_ids - observed_ids
    unknown_ids = observed_ids - expected_ids

    if missing_ids or unknown_ids:
        raise ConceptIntegrityError(
            f"Concept identifier mismatch. "
            f"Missing: {sorted(missing_ids)}. "
            f"Unknown: {sorted(unknown_ids)}."
        )

    for concept_id in expected_ids:

        if observed[concept_id] != concept_index[concept_id]:
            raise ConceptIntegrityError(
                f"Modified concept record: {concept_id}"
            )

    if result.get("total_concepts") != len(concept_index):
        raise ConceptIntegrityError(
            "Total concept count does not reconcile."
        )

    return {
        "valid": True,
        "expected_concepts": len(concept_index),
        "retained_concepts": len(observed),
        "missing_concepts": 0,
        "unknown_concepts": 0,
        "duplicate_concepts": 0,
        "modified_concept_records": 0,
        "concept_retention": (
            len(observed) / len(concept_index)
            if concept_index
            else None
        ),
    }


def group_lecture_topics(
    organised_summary: dict,
    client,
    model: str,
    configuration: str | None = None,
) -> dict:

    selected_configuration = (
        resolve_production_configuration(
            configuration
        )
    )

    if not isinstance(organised_summary, dict):
        raise ValueError(
            "Organised summary must be a dictionary."
        )

    if not isinstance(model, str) or not model.strip():
        raise ValueError(
            "A valid model name is required."
        )

    original_summary = deepcopy(organised_summary)

    concept_index = build_concept_index(
        deepcopy(original_summary)
    )

    result = discover_experimental_topics(
        organised_summary=deepcopy(original_summary),
        client=client,
        model=model,
        configuration=selected_configuration,
    )

    if result.get("configuration") != selected_configuration:
        raise ProductionGroupingError(
            "Unexpected effective configuration."
        )

    if result.get("model") != model:
        raise ProductionGroupingError(
            "Unexpected effective model."
        )

    integrity = validate_concept_integrity(
        result,
        concept_index,
    )

    if organised_summary != original_summary:
        raise ConceptIntegrityError(
            "Original organised summary was modified."
        )

    result["production_metadata"] = {
        "requested_configuration": selected_configuration,
        "effective_configuration": selected_configuration,
        "model": model,
        "automatic_fallback_enabled": False,
        "fallback_used": False,
        "concept_integrity": integrity,
    }

    return result
