"""Test offline runner safeguards in isolated subprocesses."""

import subprocess
import sys
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
RUNNER = SCRIPTS / "run_backend_offline.py"


class OfflineRunnerTests(unittest.TestCase):

    def run_isolated(self, source):
        return subprocess.run(
            [sys.executable, "-c", source],
            cwd=SCRIPTS,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def expect_success(self, source):
        result = self.run_isolated(source)

        self.assertEqual(
            result.returncode,
            0,
            result.stdout + result.stderr,
        )

    def test_credentials_are_removed(self):
        self.expect_success("""
import os
import run_backend_offline as runner

for name in runner.CREDENTIAL_VARIABLES:
    os.environ[name] = "synthetic-test-value"

runner.prepare_environment()

for name in runner.CREDENTIAL_VARIABLES:
    assert name not in os.environ
""")

    def test_offline_environment_flags(self):
        self.expect_success("""
import os
import run_backend_offline as runner

runner.prepare_environment()

for name in (
    "PYTHON_DOTENV_DISABLED",
    "HF_HUB_OFFLINE",
    "TRANSFORMERS_OFFLINE",
    "HF_DATASETS_OFFLINE",
):
    assert os.environ[name] == "1"
""")

    def test_socket_connection_is_blocked(self):
        self.expect_success("""
import socket
import run_backend_offline as runner

runner.prepare_environment()

with socket.socket() as connection:
    try:
        connection.connect(("127.0.0.1", 9))
    except RuntimeError as error:
        assert "socket.connect" in str(error)
    else:
        raise AssertionError("Connection was not blocked")

assert runner.network_attempts == ["socket.connect"]
""")

    def test_dns_lookup_is_blocked(self):
        self.expect_success("""
import socket
import run_backend_offline as runner

runner.prepare_environment()

try:
    socket.getaddrinfo("example.invalid", 443)
except RuntimeError as error:
    assert "socket.getaddrinfo" in str(error)
else:
    raise AssertionError("DNS lookup was not blocked")

assert runner.network_attempts == ["socket.getaddrinfo"]
""")

    def test_unapproved_module_is_rejected(self):
        result = subprocess.run(
            [
                sys.executable,
                str(RUNNER),
                "unapproved_test_module",
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=15,
        )

        self.assertNotEqual(result.returncode, 0)

        self.assertIn(
            "Unapproved test modules",
            result.stdout,
        )

    def test_import_does_not_install_guard(self):
        self.expect_success("""
import os
import sys
from unittest.mock import patch

os.environ["GEMINI_API_KEY"] = "synthetic-test-value"

original_directory = os.getcwd()
original_path = list(sys.path)

with patch.object(sys, "addaudithook") as install_hook:
    import run_backend_offline as runner

    install_hook.assert_not_called()

assert runner.network_attempts == []
assert os.getcwd() == original_directory
assert sys.path == original_path
assert os.environ["GEMINI_API_KEY"] == "synthetic-test-value"
""")


    def test_caught_network_violation_fails_runner(self):
        self.expect_success("""
import socket
import sys
import types
import unittest

import run_backend_offline as runner

module = types.ModuleType("synthetic_offline_test")

class SyntheticTest(unittest.TestCase):
    def test_caught_network_operation(self):
        with socket.socket() as connection:
            try:
                connection.connect(("127.0.0.1", 9))
            except RuntimeError:
                pass

module.SyntheticTest = SyntheticTest

sys.modules[module.__name__] = module

runner.APPROVED_MODULES = (module.__name__,)
sys.argv = ["run_backend_offline.py", module.__name__]

result = runner.main()

assert result == 1
assert runner.network_attempts == ["socket.connect"]
""")

    def test_dotenv_loading_is_disabled(self):
        self.expect_success("""
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import run_backend_offline as runner
from dotenv import load_dotenv

runner.prepare_environment()

with TemporaryDirectory() as directory:
    path = Path(directory) / ".env"

    path.write_text(
        "GEMINI_API_KEY=synthetic-offline-test-value\\n",
        encoding="utf-8",
    )

    loaded = load_dotenv(
        dotenv_path=path,
        override=True,
    )

    assert loaded is False
    assert "GEMINI_API_KEY" not in os.environ
""")

if __name__ == "__main__":
    unittest.main(verbosity=2)
