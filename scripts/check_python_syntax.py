"""Validate tracked Python source without importing or executing it."""

import ast
import subprocess
import sys
import tokenize
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def tracked_python_files():
    output = subprocess.check_output(
        ["git", "ls-files", "-z", "--", "*.py"],
        cwd=ROOT,
    )

    return sorted(
        Path(name.decode("utf-8"))
        for name in output.split(b"\0")
        if name
    )


def main():
    files = tracked_python_files()

    if not files:
        print("[FAIL] No tracked Python files found")
        return 1

    failures = []

    for relative in files:
        path = ROOT / relative

        try:
            with tokenize.open(path) as source:
                text = source.read()

            ast.parse(
                text,
                filename=str(relative),
            )

            # Also detect compile-time syntax restrictions
            # that AST construction alone may not reject.
            compile(
                text,
                str(relative),
                "exec",
                dont_inherit=True,
            )

        except (
            SyntaxError,
            UnicodeError,
            OSError,
            ValueError,
        ) as error:
            failures.append(relative)

            print(f"[FAIL] {relative}")
            print(f"       {error}")

    print("\n===== PYTHON SYNTAX VERIFICATION =====")
    print(f"Tracked files: {len(files)}")
    print(f"Passed: {len(files) - len(failures)}")
    print(f"Failed: {len(failures)}")

    if failures:
        return 1

    print("[PASS] All tracked Python files are valid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
