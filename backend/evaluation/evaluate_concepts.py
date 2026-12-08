
def evaluate_concepts(expected_concepts, predicted_concepts):
    expected_ids = {
        concept["concept_id"]
        for concept in expected_concepts
    }

    matched_ids = set()
    false_positive_ids = []

    for concept in predicted_concepts:
        concept_id = concept["concept_id"]

        if (
            concept_id in expected_ids
            and concept_id not in matched_ids
        ):
            matched_ids.add(concept_id)
        else:
            false_positive_ids.append(concept_id)

    true_positives = len(matched_ids)
    false_positives = len(false_positive_ids)
    false_negatives = len(expected_ids - matched_ids)

    precision = (
        true_positives / (true_positives + false_positives)
        if true_positives + false_positives else 0.0
    )

    recall = (
        true_positives / (true_positives + false_negatives)
        if true_positives + false_negatives else 0.0
    )

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )

    return {
        "true_positives": true_positives,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "missing_concepts": sorted(expected_ids - matched_ids),
        "unexpected_predictions": false_positive_ids,
    }
