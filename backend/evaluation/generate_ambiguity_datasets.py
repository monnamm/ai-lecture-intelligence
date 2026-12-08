
import json
import hashlib

from pathlib import Path

from lecture_topic_grouper import (
    build_concept_index,
    validate_topic_grouping,
    reconstruct_topic_sections,
)

from evaluation.multi_reference_evaluator import (
    validate_references,
    evaluate_against_references,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BACKEND_DIR
    / "evaluation"
    / "ambiguity_datasets"
)

MANIFEST_PATH = OUTPUT_DIR / "manifest.json"


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def save_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if path.exists():

        existing = json.loads(
            path.read_text(encoding="utf-8")
        )

        if existing != data:

            raise ValueError(
                f"Existing dataset differs: {path}"
            )

        print(f"[VERIFIED] {path.name}")

        return

    temporary = path.with_suffix(".json.tmp")

    temporary.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    temporary.replace(path)

    print(f"[CREATED] {path.name}")


def make_concepts(items):

    return [
        {
            "concept": name,
            "explanation": explanation,
            "timestamp": f"00:{index * 2:02d}:00",
            "classification": "explained",
        }
        for index, (name, explanation)
        in enumerate(items, start=1)
    ]


def make_reference(
    reference_id,
    rationale,
    groups,
):

    return {
        "reference_id": reference_id,
        "rationale": rationale,
        "sections": [
            {
                "title": title,
                "concept_ids": concept_ids,
            }
            for title, concept_ids in groups
        ],
    }


def build_dataset(
    name,
    subject,
    items,
    ambiguous_id,
    ambiguity_type,
    references,
):

    return {
        "dataset_name": name,

        "dataset_type":
            "synthetic_semantic_ambiguity",

        "subject": subject,

        "chunk_count": 4,

        "total_concepts": len(items),

        "explained_concepts":
            make_concepts(items),

        "mentioned_concepts": [],

        "uncertain_concepts": [],

        "ambiguity_metadata": {
            "ambiguity_type": ambiguity_type,
            "ambiguous_concept_ids": [
                ambiguous_id
            ],
            "reference_review_status":
                "pending_qualitative_review",
        },

        "reference_sections":
            references[0]["sections"],

        "reference_partitions": references,
    }


def artificial_intelligence_dataset():

    items = [
        (
            "למידת חיזוק",
            "סוכן לומד מדיניות פעולה באמצעות "
            "אינטראקציה עם סביבה וקבלת תגמולים "
            "על הפעולות שהוא מבצע."
        ),
        (
            "תוחלת תועלת",
            "בחירת פעולה בתנאי אי ודאות לפי "
            "הממוצע המשוקלל של התועלות האפשריות "
            "וההסתברויות שלהן."
        ),
        (
            "רשתות עצביות",
            "מודלים חישוביים המורכבים משכבות "
            "של יחידות המקבלות קלט ומבצעות "
            "טרנספורמציות באמצעות משקלים."
        ),
        (
            "פונקציית ערך",
            "הערכת התגמול המצטבר הצפוי בעתיד "
            "כאשר הסוכן נמצא במצב מסוים "
            "ופועל לפי מדיניות נתונה."
        ),
        (
            "בעיית השודד מרובה הזרועות",
            "בעיית החלטה חוזרת שבה יש לבחור "
            "בין פעולות בעלות התפלגויות תגמול "
            "שאינן ידועות מראש."
        ),
        (
            "התפשטות לאחור",
            "חישוב גרדיאנטים של פונקציית ההפסד "
            "ביחס למשקלי הרשת באמצעות כלל "
            "השרשרת."
        ),
        (
            "מדיניות פעולה",
            "כלל הקובע כיצד הסוכן בוחר פעולות "
            "בהתאם למצב שבו הוא נמצא "
            "בסביבה."
        ),
        (
            "חקירה וניצול",
            "איזון בין בחירת פעולות מוכרות "
            "בעלות תגמול צפוי גבוה לבין "
            "בחינת פעולות חדשות לצורך "
            "למידת מידע על תגמולים עתידיים."
        ),
        (
            "קבלת החלטות בתנאי אי ודאות",
            "בחירה בין חלופות כאשר תוצאות "
            "הפעולות אינן ידועות בוודאות "
            "ויש להתחשב במידע ובהסתברויות."
        ),
        (
            "פונקציית אקטיבציה",
            "פונקציה המופעלת על הקלט המשוקלל "
            "של יחידה עצבית ומאפשרת לרשת "
            "לייצג קשרים לא לינאריים."
        ),
    ]

    references = [
        make_reference(
            "R001",
            "Exploration and exploitation is "
            "grouped with reinforcement learning "
            "because it governs agent behaviour "
            "and learning from rewards.",
            [
                (
                    "למידת חיזוק",
                    ["C001", "C004", "C007", "C008"],
                ),
                (
                    "קבלת החלטות בתנאי אי ודאות",
                    ["C002", "C005", "C009"],
                ),
                (
                    "רשתות עצביות",
                    ["C003", "C006", "C010"],
                ),
            ],
        ),
        make_reference(
            "R002",
            "Exploration and exploitation is "
            "grouped with uncertain decision-making "
            "because it describes the trade-off "
            "between information acquisition "
            "and expected reward.",
            [
                (
                    "למידת חיזוק",
                    ["C001", "C004", "C007"],
                ),
                (
                    "קבלת החלטות בתנאי אי ודאות",
                    ["C002", "C005", "C008", "C009"],
                ),
                (
                    "רשתות עצביות",
                    ["C003", "C006", "C010"],
                ),
            ],
        ),
    ]

    return build_dataset(
        name="ai_semantic_ambiguity_v1",
        subject="Artificial Intelligence",
        items=items,
        ambiguous_id="C008",
        ambiguity_type="overlapping_academic_topics",
        references=references,
    )


def cognitive_psychology_dataset():

    items = [
        (
            "זיכרון אפיזודי",
            "מערכת זיכרון המאפשרת לזכור "
            "אירועים אישיים ואת ההקשר שבו "
            "הם התרחשו."
        ),
        (
            "בקרה מעכבת",
            "יכולת לדכא תגובות אוטומטיות "
            "או מידע שאינו רלוונטי "
            "למטרה הנוכחית."
        ),
        (
            "תפיסת עומק",
            "יכולת להעריך מרחקים ומיקום "
            "של עצמים במרחב באמצעות "
            "רמזים חזותיים."
        ),
        (
            "זיכרון סמנטי",
            "מערכת זיכרון הכוללת ידע כללי "
            "על מושגים עובדות ומשמעויות "
            "שאינו תלוי באירוע אישי מסוים."
        ),
        (
            "גמישות קוגניטיבית",
            "יכולת להתאים אסטרטגיות חשיבה "
            "והתנהגות לדרישות משתנות "
            "של משימה או סביבה."
        ),
        (
            "קביעות תפיסתית",
            "שמירה על תפיסה יציבה של "
            "תכונות עצמים למרות שינויים "
            "בתנאי הצפייה."
        ),
        (
            "קידוד זיכרון",
            "תהליך שבו מידע מעובד ומיוצג "
            "באופן המאפשר את אחסונו "
            "ושליפתו בהמשך."
        ),
        (
            "זיכרון עבודה",
            "מערכת בעלת קיבולת מוגבלת "
            "המחזיקה מידע באופן זמני "
            "ומאפשרת עיבוד פעיל שלו "
            "לצורך ביצוע משימות."
        ),
        (
            "מעבר בין משימות",
            "יכולת לשנות את מערך הכללים "
            "והתגובות הפעיל כאשר עוברים "
            "ממשימה אחת לאחרת."
        ),
        (
            "ארגון תפיסתי",
            "תהליך שבו מערכת התפיסה "
            "מארגנת גירויים חזותיים "
            "ליחידות בעלות משמעות."
        ),
    ]

    references = [
        make_reference(
            "R001",
            "Working memory is grouped with "
            "memory systems because it supports "
            "temporary storage and manipulation "
            "of information.",
            [
                (
                    "מערכות זיכרון",
                    ["C001", "C004", "C007", "C008"],
                ),
                (
                    "תפקודים ניהוליים",
                    ["C002", "C005", "C009"],
                ),
                (
                    "תפיסה חזותית",
                    ["C003", "C006", "C010"],
                ),
            ],
        ),
        make_reference(
            "R002",
            "Working memory is grouped with "
            "executive functions because it "
            "supports goal-directed cognitive "
            "control and active information use.",
            [
                (
                    "מערכות זיכרון",
                    ["C001", "C004", "C007"],
                ),
                (
                    "תפקודים ניהוליים",
                    ["C002", "C005", "C008", "C009"],
                ),
                (
                    "תפיסה חזותית",
                    ["C003", "C006", "C010"],
                ),
            ],
        ),
    ]

    return build_dataset(
        name="cognitive_psychology_ambiguity_v1",
        subject="Cognitive Psychology",
        items=items,
        ambiguous_id="C008",
        ambiguity_type="shared_cognitive_mechanisms",
        references=references,
    )


def computational_biology_dataset():

    items = [
        (
            "הפחתת ממדים",
            "ייצוג נתונים בעלי מספר רב של "
            "משתנים באמצעות מספר קטן יותר "
            "של ממדים תוך שימור מידע חשוב."
        ),
        (
            "ביטוי גנים דיפרנציאלי",
            "זיהוי גנים שרמות הביטוי שלהם "
            "שונות באופן מובהק בין "
            "קבוצות או תנאים ניסויים."
        ),
        (
            "יישור רצפים",
            "השוואת רצפים ביולוגיים באמצעות "
            "התאמת עמדות לצורך זיהוי "
            "דמיון והבדלים ביניהם."
        ),
        (
            "ערכים עצמיים",
            "ערכים המתארים את גורם השינוי "
            "לאורך כיוונים עצמיים של "
            "טרנספורמציה לינארית."
        ),
        (
            "נרמול נתוני ביטוי גנים",
            "התאמת מדידות ביטוי גנים "
            "כדי לצמצם הבדלים טכניים "
            "ולאפשר השוואה בין דגימות."
        ),
        (
            "מטריצת ניקוד",
            "מטריצה המגדירה ציונים עבור "
            "התאמה או החלפה של תווים "
            "ביישור רצפים ביולוגיים."
        ),
        (
            "מטריצת שונות משותפת",
            "מטריצה המתארת את השונות "
            "של משתנים ואת מידת השינוי "
            "המשותף ביניהם."
        ),
        (
            "ניתוח רכיבים עיקריים",
            "שיטה לינארית המייצגת נתונים "
            "באמצעות כיוונים אורתוגונליים "
            "של שונות מרבית ומשמשת גם "
            "להצגת דפוסים בדגימות ביטוי גנים."
        ),
        (
            "ניתוח אשכולות של ביטוי גנים",
            "קיבוץ גנים או דגימות בעלי "
            "דפוסי ביטוי דומים לצורך "
            "זיהוי מבנים בנתונים."
        ),
        (
            "קנס פערים",
            "עלות המוקצית להכנסת פער "
            "ביישור רצפים כדי לייצג "
            "הוספות או מחיקות אפשריות."
        ),
    ]

    references = [
        make_reference(
            "R001",
            "PCA is grouped with dimensionality "
            "reduction because it projects data "
            "onto principal variance directions.",
            [
                (
                    "הפחתת ממדים ושיטות לינאריות",
                    ["C001", "C004", "C007", "C008"],
                ),
                (
                    "ניתוח ביטוי גנים",
                    ["C002", "C005", "C009"],
                ),
                (
                    "יישור רצפים ביולוגיים",
                    ["C003", "C006", "C010"],
                ),
            ],
        ),
        make_reference(
            "R002",
            "PCA is grouped with gene expression "
            "analysis because it is used to explore "
            "sample structure and variation "
            "in expression datasets.",
            [
                (
                    "הפחתת ממדים ושיטות לינאריות",
                    ["C001", "C004", "C007"],
                ),
                (
                    "ניתוח ביטוי גנים",
                    ["C002", "C005", "C008", "C009"],
                ),
                (
                    "יישור רצפים ביולוגיים",
                    ["C003", "C006", "C010"],
                ),
            ],
        ),
    ]

    return build_dataset(
        name="computational_biology_ambiguity_v1",
        subject="Computational Biology",
        items=items,
        ambiguous_id="C008",
        ambiguity_type="interdisciplinary_methods",
        references=references,
    )


def build_ai_input(dataset):

    return {
        key: dataset[key]
        for key in (
            "chunk_count",
            "explained_concepts",
            "mentioned_concepts",
            "uncertain_concepts",
        )
    }


def reconstruct_references(dataset):

    concept_index = build_concept_index(
        build_ai_input(dataset)
    )

    references = []

    for reference in dataset["reference_partitions"]:

        response = {
            "sections": reference["sections"]
        }

        validation = validate_topic_grouping(
            response,
            concept_index,
        )

        if not validation["valid"]:

            raise ValueError(
                validation["errors"]
            )

        summary = reconstruct_topic_sections(
            response,
            concept_index,
        )

        references.append({
            "reference_id":
                reference["reference_id"],

            "rationale":
                reference["rationale"],

            "summary": summary,
        })

    validate_references(references)

    return concept_index, references


def membership_pairs(summary):

    from itertools import combinations

    pairs = set()

    for section in summary["sections"]:

        ids = sorted(
            concept["concept_id"]
            for concept in section["concepts"]
        )

        pairs.update(combinations(ids, 2))

    return pairs


def validate_dataset(dataset):

    concept_index, references = (
        reconstruct_references(dataset)
    )

    assert len(concept_index) == 10

    assert len(references) == 2

    assert dataset["reference_sections"] == (
        dataset["reference_partitions"][0]["sections"]
    )

    primary = references[0]["summary"]

    alternative = references[1]["summary"]

    primary_pairs = membership_pairs(primary)

    alternative_pairs = membership_pairs(alternative)

    removed_pairs = primary_pairs - alternative_pairs

    added_pairs = alternative_pairs - primary_pairs

    changed_pairs = removed_pairs | added_pairs

    ambiguous_id = dataset["ambiguity_metadata"][
        "ambiguous_concept_ids"
    ][0]

    assert len(primary_pairs) == 12

    assert len(alternative_pairs) == 12

    assert len(removed_pairs) == 3

    assert len(added_pairs) == 3

    assert all(
        ambiguous_id in pair
        for pair in changed_pairs
    )

    result = evaluate_against_references(
        prediction=alternative,
        references=references,
    )

    assert result["primary_reference_f1"] == 0.75

    assert result["best_reference_f1"] == 1.0

    assert result["alternative_exact_match"]

    return {
        "valid": True,
        "concept_count": len(concept_index),
        "reference_count": len(references),
        "possible_pairs": 45,
        "primary_positive_pairs": len(primary_pairs),
        "alternative_positive_pairs":
            len(alternative_pairs),
        "changed_pair_relationships":
            len(changed_pairs),
        "removed_pairs": [
            list(pair)
            for pair in sorted(removed_pairs)
        ],
        "added_pairs": [
            list(pair)
            for pair in sorted(added_pairs)
        ],
        "ambiguous_concept":
            concept_index[ambiguous_id]["concept"],
        "alternative_strict_f1":
            result["primary_reference_f1"],
        "alternative_best_f1":
            result["best_reference_f1"],
    }


def main():

    if not __debug__:

        raise RuntimeError(
            "Run without Python optimisation."
        )

    print("SEMANTIC AMBIGUITY BENCHMARK GENERATION")
    print("=" * 60)

    datasets = {
        "artificial_intelligence":
            artificial_intelligence_dataset(),

        "cognitive_psychology":
            cognitive_psychology_dataset(),

        "computational_biology":
            computational_biology_dataset(),
    }

    entries = []

    for key, dataset in datasets.items():

        validation = validate_dataset(dataset)

        path = OUTPUT_DIR / f"{key}.json"

        save_json(path, dataset)

        entries.append({
            "dataset_key": key,

            "dataset_name":
                dataset["dataset_name"],

            "subject":
                dataset["subject"],

            "dataset_path":
                str(path.relative_to(BACKEND_DIR)),

            "dataset_sha256":
                hash_file(path),

            "validation": validation,
        })

        print(
            f"[PASS] {dataset['subject']} | "
            f"10 concepts | 2 references"
        )

        print(
            "  Ambiguous concept:",
            validation["ambiguous_concept"],
        )

        print(
            "  Changed pair relationships:",
            validation["changed_pair_relationships"],
        )

        print(
            "  Alternative strict F1:",
            validation["alternative_strict_f1"],
        )

        print(
            "  Alternative best F1:",
            validation["alternative_best_f1"],
        )

    manifest = {
        "experiment_type":
            "semantic_ambiguity_robustness",

        "dataset_count": len(entries),

        "total_concepts": sum(
            entry["validation"]["concept_count"]
            for entry in entries
        ),

        "total_reference_partitions": sum(
            entry["validation"]["reference_count"]
            for entry in entries
        ),

        "total_possible_pairs": sum(
            entry["validation"]["possible_pairs"]
            for entry in entries
        ),

        "total_changed_pair_relationships": sum(
            entry["validation"][
                "changed_pair_relationships"
            ]
            for entry in entries
        ),

        "planned_configurations": [
            "v1_baseline",
            "v3_timestamp_hidden",
        ],

        "reference_review_status":
            "pending_qualitative_review",

        "datasets": entries,

        "limitations": [
            "Synthetic academic benchmarks.",
            "References are not independently "
            "expert-reviewed.",
            "Each dataset contains one deliberately "
            "ambiguous concept.",
            "Approved alternatives are not "
            "necessarily exhaustive.",
            "All three datasets use the same "
            "structural ambiguity pattern.",
        ],

        "production_configuration_selected": False,
    }

    save_json(MANIFEST_PATH, manifest)

    print("\nFINAL BENCHMARK VALIDATION")
    print("=" * 60)

    print("Datasets:", manifest["dataset_count"])

    print("Distinct concepts:", manifest["total_concepts"])

    print(
        "Reference partitions:",
        manifest["total_reference_partitions"],
    )

    print(
        "Possible concept pairs:",
        manifest["total_possible_pairs"],
    )

    print(
        "Changed pair relationships:",
        manifest["total_changed_pair_relationships"],
    )

    print("Dataset validation: PASS")

    print("Reference partition validation: PASS")

    print("Academic reference review: PENDING")

    print("Original datasets modified: 0")

    print("API requests: 0")

    print("\nManifest:")
    print(MANIFEST_PATH)

    print("\nManifest SHA-256:")
    print(hash_file(MANIFEST_PATH))

    print("\nAmbiguity datasets generated successfully.")


if __name__ == "__main__":

    main()
