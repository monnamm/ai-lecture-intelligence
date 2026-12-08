"""Offline tests for production Gemini SDK integration."""

import unittest

from unittest.mock import Mock, patch

from google import genai
from google.genai import models, types

import production_gemini


class TestProductionGemini(unittest.TestCase):

    def setUp(self):

        self.init = Mock(return_value=None)
        self.generate = Mock(
            return_value="offline response"
        )

        self.pacer = Mock()

        self.pacer.execute.side_effect = (
            lambda operation, *args, **kwargs:
            operation(*args, **kwargs)
        )

        patches = [
            patch.object(
                genai.Client, "__init__", self.init
            ),
            patch.object(
                models.Models,
                "generate_content",
                self.generate,
            ),
            patch.object(
                production_gemini,
                "production_pacer",
                self.pacer,
            ),
            patch.object(
                production_gemini,
                "_installed",
                False,
            ),
            patch(
                "importlib.metadata.version",
                return_value="3.0.0",
            ),
        ]

        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def install(self):
        production_gemini.install_production_gemini()

    def construct_client(self, **kwargs):

        client = object.__new__(genai.Client)

        genai.Client.__init__(
            client,
            api_key="offline-test-key",
            **kwargs,
        )

        return self.init.call_args.kwargs[
            "http_options"
        ]

    def generate_content(self, **kwargs):

        instance = object()

        return models.Models.generate_content(
            instance,
            model="offline-model",
            contents="offline transcript",
            **kwargs,
        )

    def test_incompatible_sdk_version(self):

        with patch(
            "importlib.metadata.version",
            return_value="99.0.0",
        ):
            with self.assertRaises(RuntimeError):
                self.install()

        self.assertFalse(
            production_gemini._installed
        )

        self.assertIs(
            genai.Client.__init__, self.init
        )

    def test_idempotent_installation(self):

        self.install()

        first_init = genai.Client.__init__
        first_generate = models.Models.generate_content

        self.install()

        self.assertIs(
            genai.Client.__init__, first_init
        )

        self.assertIs(
            models.Models.generate_content,
            first_generate,
        )

    def test_default_retry_policy(self):

        self.install()

        options = self.construct_client()

        self.assertEqual(
            options.retry_options.attempts, 1
        )

    def test_dictionary_http_options(self):

        self.install()

        options = self.construct_client(
            http_options={
                "timeout": 30000,
                "retry_options": {"attempts": 5},
            }
        )

        self.assertEqual(
            options.retry_options.attempts, 1
        )

        self.assertEqual(options.timeout, 30000)

    def test_typed_http_options(self):

        self.install()

        original = types.HttpOptions(
            timeout=45000,
            retry_options=types.HttpRetryOptions(
                attempts=5
            ),
        )

        options = self.construct_client(
            http_options=original
        )

        self.assertEqual(
            options.retry_options.attempts, 1
        )

        self.assertEqual(options.timeout, 45000)

        self.assertEqual(
            original.retry_options.attempts, 5
        )

        self.assertIsNot(options, original)

    def test_invalid_http_options(self):

        self.install()

        with self.assertRaises(TypeError):
            self.construct_client(
                http_options="invalid"
            )

        self.init.assert_not_called()

    def test_generation_uses_shared_pacer(self):

        self.install()

        result = self.generate_content()

        self.assertEqual(
            result, "offline response"
        )

        self.pacer.execute.assert_called_once()
        self.generate.assert_called_once()

        args = self.pacer.execute.call_args.args

        self.assertIs(args[0], self.generate)

        self.assertEqual(
            self.generate.call_args.kwargs["model"],
            "offline-model",
        )

        self.assertEqual(
            self.generate.call_args.kwargs["contents"],
            "offline transcript",
        )

    def test_multiple_generations_use_same_pacer(self):

        self.install()

        for _ in range(3):
            self.generate_content()

        self.assertEqual(
            self.pacer.execute.call_count, 3
        )

        self.assertEqual(
            self.generate.call_count, 3
        )

    def test_generation_exception_propagates(self):

        self.install()

        error = RuntimeError(
            "Simulated provider failure"
        )

        self.generate.side_effect = error

        with self.assertRaises(RuntimeError) as caught:
            self.generate_content()

        self.assertIs(caught.exception, error)

        self.pacer.execute.assert_called_once()
        self.generate.assert_called_once()

    def test_dictionary_http_override_rejected(self):

        self.install()

        for key in ("http_options", "httpOptions"):
            for value in (
                {},
                {"retry_options": {"attempts": 5}},
            ):
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ValueError):
                        self.generate_content(
                            config={key: value}
                        )

        self.pacer.execute.assert_not_called()
        self.generate.assert_not_called()

    def test_typed_http_override_rejected(self):

        self.install()

        config = types.GenerateContentConfig(
            http_options=types.HttpOptions()
        )

        with self.assertRaises(ValueError):
            self.generate_content(config=config)

        self.pacer.execute.assert_not_called()
        self.generate.assert_not_called()

    def test_normal_generation_config_allowed(self):

        self.install()

        config = types.GenerateContentConfig(
            temperature=0
        )

        self.generate_content(config=config)

        self.assertIs(
            self.generate.call_args.kwargs["config"],
            config,
        )

        self.pacer.execute.assert_called_once()

    def test_positional_client_arguments_rejected(self):

        self.install()

        with self.assertRaises(TypeError):
            genai.Client.__init__(
                object(), "offline-key"
            )

        self.init.assert_not_called()

    def test_positional_generation_arguments_rejected(self):

        self.install()

        with self.assertRaises(TypeError):
            models.Models.generate_content(
                object(), "offline-model"
            )

        self.pacer.execute.assert_not_called()
        self.generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
