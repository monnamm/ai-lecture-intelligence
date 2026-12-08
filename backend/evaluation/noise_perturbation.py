
import random
import re

from copy import deepcopy


NOISE_LEVELS = {
    "clean": 0.0,
    "light": 0.10,
    "moderate": 0.20,
    "heavy": 0.35,
}


CLASSIFICATION_KEYS = (
    "explained_concepts",
    "mentioned_concepts",
    "uncertain_concepts",
)


FILLER_PHRASES = (
    "אה",
    "אממ",
    "בעצם",
    "כאילו",
    "זאת אומרת",
)


NOISE_OPERATIONS = (
    "character_deletion",
    "character_transposition",
    "word_repetition",
    "filler_insertion",
)


def is_eligible_word(word):

    return (
        len(word) >= 4
        and word.isalpha()
        and bool(re.search(r"[\u05D0-\u05EA]", word))
    )


def delete_character(word, rng):

    position = rng.randrange(
        1,
        len(word) - 1,
    )

    return (
        word[:position]
        + word[position + 1:]
    )


def transpose_characters(word, rng):

    positions = [
        position
        for position in range(1, len(word) - 2)
        if word[position] != word[position + 1]
    ]

    if not positions:

        return delete_character(word, rng)

    position = rng.choice(positions)

    characters = list(word)

    characters[position], characters[position + 1] = (
        characters[position + 1],
        characters[position],
    )

    return "".join(characters)


def apply_noise_operation(word, operation, rng):

    if operation == "character_deletion":

        return delete_character(word, rng)

    if operation == "character_transposition":

        return transpose_characters(word, rng)

    if operation == "word_repetition":

        return f"{word} {word}"

    if operation == "filler_insertion":

        filler = rng.choice(FILLER_PHRASES)

        return f"{filler} {word}"

    raise ValueError(
        f"Unsupported noise operation: {operation}"
    )


def perturb_explanation(text, noise_level, rng):

    if noise_level not in NOISE_LEVELS:

        raise ValueError(
            f"Unsupported noise level: {noise_level}"
        )

    rate = NOISE_LEVELS[noise_level]

    # Preserve whitespace and punctuation.

    tokens = re.findall(
        r"\w+|[^\w\s]+|\s+",
        text,
        flags=re.UNICODE,
    )

    word_positions = [
        index
        for index, token in enumerate(tokens)
        if token.isalnum()
    ]

    eligible_positions = [
        index
        for index, token in enumerate(tokens)
        if is_eligible_word(token)
    ]

    original_word_count = len(word_positions)

    requested_operations = round(
        original_word_count * rate
    )

    operation_count = min(
        requested_operations,
        len(eligible_positions),
    )

    selected_positions = sorted(
        rng.sample(
            eligible_positions,
            operation_count,
        )
    )

    changes = []

    for position in selected_positions:

        original = tokens[position]

        operation = rng.choice(
            NOISE_OPERATIONS
        )

        replacement = apply_noise_operation(
            original,
            operation,
            rng,
        )

        assert replacement != original

        tokens[position] = replacement

        changes.append({
            "token_position": position,
            "operation": operation,
            "original": original,
            "replacement": replacement,
        })

    perturbed_text = "".join(tokens)

    return {
        "original_text": text,
        "perturbed_text": perturbed_text,
        "noise_level": noise_level,
        "target_noise_rate": rate,
        "original_word_count": original_word_count,
        "eligible_word_count": len(eligible_positions),
        "requested_operations": requested_operations,
        "applied_operations": len(changes),
        "realised_noise_rate": (
            len(changes) / original_word_count
            if original_word_count
            else 0.0
        ),
        "changes": changes,
    }


def create_noise_variant(dataset, noise_level, seed):

    if noise_level not in NOISE_LEVELS:

        raise ValueError(
            f"Unsupported noise level: {noise_level}"
        )

    rng = random.Random(seed)

    variant = deepcopy(dataset)

    concept_changes = []

    total_words = 0
    total_requested_operations = 0
    total_operations = 0
    modified_explanations = 0

    for classification_key in CLASSIFICATION_KEYS:

        concepts = variant.get(
            classification_key,
            [],
        )

        for concept in concepts:

            original_explanation = concept["explanation"]

            result = perturb_explanation(
                original_explanation,
                noise_level,
                rng,
            )

            concept["explanation"] = (
                result["perturbed_text"]
            )

            total_words += (
                result["original_word_count"]
            )

            total_requested_operations += (
                result["requested_operations"]
            )

            total_operations += (
                result["applied_operations"]
            )

            if (
                original_explanation
                != concept["explanation"]
            ):

                modified_explanations += 1

            concept_changes.append({
                "concept": concept["concept"],
                "timestamp": concept["timestamp"],
                "classification_key": classification_key,
                **result,
            })

    variant["dataset_name"] = (
        f"{dataset['dataset_name']}"
        f"_noise_{noise_level}_seed_{seed}"
    )

    variant["dataset_type"] = (
        "synthetic_explanation_noise"
    )

    variant["perturbation"] = {
        "type": "explanation_noise",
        "source_dataset": dataset["dataset_name"],
        "noise_level": noise_level,
        "seed": seed,
        "target_noise_rate": NOISE_LEVELS[noise_level],
        "original_word_count": total_words,
        "requested_operations": total_requested_operations,
        "applied_operations": total_operations,
        "modified_explanations": modified_explanations,
        "realised_noise_rate": (
            total_operations / total_words
            if total_words
            else 0.0
        ),
        "concept_changes": concept_changes,
    }

    return variant
