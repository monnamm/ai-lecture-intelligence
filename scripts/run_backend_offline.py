"""Run explicitly approved backend tests with network safeguards."""

import argparse
import os
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"

APPROVED_MODULES = (
    "test_api_concurrency",
    "test_lecture_concurrency",
    "test_processing_eligibility",
    "evaluation.test_ai_request_pacer",
)

CREDENTIAL_VARIABLES = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_GENAI_USE_VERTEXAI",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "HF_TOKEN",
    "HUGGING_FACE_HUB_TOKEN",
)

NETWORK_EVENTS = {
    "socket.connect",
    "socket.getaddrinfo",
    "socket.gethostbyname",
    "socket.gethostbyaddr",
    "socket.getnameinfo",
    "socket.sendto",
    "socket.sendmsg",
}

network_attempts = []


def prevent_network(event, args):
    if event in NETWORK_EVENTS:
        network_attempts.append(event)

        raise RuntimeError(
            f"Offline test network operation blocked: {event}"
        )


def prepare_environment():
    for name in CREDENTIAL_VARIABLES:
        os.environ.pop(name, None)

    os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_DATASETS_OFFLINE"] = "1"

    sys.path.insert(0, str(BACKEND))

    os.chdir(BACKEND)

    sys.addaudithook(prevent_network)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
    )

    parser.add_argument(
        "modules",
        nargs="*",
        help="Optional subset of approved modules",
    )

    args = parser.parse_args()

    selected = tuple(
        args.modules or APPROVED_MODULES
    )

    unexpected = set(selected) - set(APPROVED_MODULES)

    if unexpected:
        print("[FAIL] Unapproved test modules:")

        for name in sorted(unexpected):
            print(f"  - {name}")

        return 1

    prepare_environment()

    print("===== OFFLINE BACKEND TEST RUNNER =====")
    print("Credential isolation: enabled")
    print("Python network protection: enabled")
    print("Unrestricted test discovery: disabled")

    for name in selected:
        print(f"Approved module: {name}")

    suite = unittest.defaultTestLoader.loadTestsFromNames(
        selected
    )

    count = suite.countTestCases()

    if count == 0:
        print("[FAIL] No tests loaded")
        return 1

    print(f"\nLoaded test cases: {count}", flush=True)

    result = unittest.TextTestRunner(
        verbosity=2,
    ).run(suite)

    print("\n===== OFFLINE VERIFICATION SUMMARY =====")
    print(f"Tests executed: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    print(f"Blocked network attempts: {len(network_attempts)}")

    if network_attempts:
        print("[FAIL] Unexpected network activity detected")
        return 1

    if not result.wasSuccessful():
        return 1

    if result.skipped or result.expectedFailures:
        print("[FAIL] Incomplete acceptance verification")
        return 1

    print("[PASS] Offline backend acceptance passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
