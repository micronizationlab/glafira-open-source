import unittest
from unittest.mock import patch

from glafira_mother_server.model_router import (
    APPROVED_PROFILES,
    ModelBusy,
    ModelInvalidResponse,
    ModelPolicyDenied,
    ModelUnavailable,
    OllamaRouter,
    validate_ollama_url,
)


class OllamaRouterTests(unittest.IsolatedAsyncioTestCase):
    def test_url_accepts_only_explicit_ipv4_loopback(self) -> None:
        self.assertEqual(validate_ollama_url("http://127.0.0.1:11434"), "http://127.0.0.1:11434")
        for value in (
            "https://127.0.0.1:11434",
            "http://localhost:11434",
            "http://0.0.0.0:11434",
            "http://192.168.1.2:11434",
            "http://127.0.0.1",
            "http://user@127.0.0.1:11434",
            "http://127.0.0.1:11434/path",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_ollama_url(value)

    async def test_generation_checks_inventory_then_calls_chat_without_pull(self) -> None:
        router = OllamaRouter("http://127.0.0.1:11434")
        tag, prefix = APPROVED_PROFILES["general"]
        paths: list[str] = []

        def fake_request(path, *, payload, max_bytes):
            paths.append(path)
            if path == "/api/tags":
                return {"models": [{"name": tag, "digest": prefix + "a" * 52}]}
            self.assertEqual(path, "/api/chat")
            self.assertEqual(payload["model"], tag)
            self.assertFalse(payload["stream"])
            return {
                "message": {"content": "ready"},
                "prompt_eval_count": 12,
                "eval_count": 5,
            }

        with patch.object(router, "_request", side_effect=fake_request):
            result = await router.generate("general", [{"role": "user", "content": "hello"}])

        self.assertEqual(result.content, "ready")
        self.assertEqual(result.input_tokens, 12)
        self.assertEqual(result.output_tokens, 5)
        self.assertEqual(paths, ["/api/tags", "/api/chat"])

    async def test_unknown_profile_is_rejected_before_network(self) -> None:
        router = OllamaRouter("http://127.0.0.1:11434")
        with self.assertRaises(ModelPolicyDenied):
            await router.generate("unapproved", [{"role": "user", "content": "hello"}])

    async def test_missing_approved_model_fails_without_download(self) -> None:
        router = OllamaRouter("http://127.0.0.1:11434")
        with patch.object(router, "_request", return_value={"models": []}) as request:
            with self.assertRaises(ModelUnavailable):
                await router.generate("general", [{"role": "user", "content": "hello"}])
        request.assert_called_once_with("/api/tags", payload=None, max_bytes=64 * 1024)

    async def test_digest_mismatch_is_denied(self) -> None:
        router = OllamaRouter("http://127.0.0.1:11434")
        tag, _ = APPROVED_PROFILES["coder-14b"]
        with patch.object(router, "_request", return_value={"models": [{"name": tag, "digest": "0" * 64}]}):
            with self.assertRaises(ModelPolicyDenied):
                await router.generate("coder-14b", [{"role": "user", "content": "write tests"}])

    async def test_oversized_model_content_is_rejected(self) -> None:
        router = OllamaRouter("http://127.0.0.1:11434")
        tag, prefix = APPROVED_PROFILES["general"]
        def fake_request(path, *, payload, max_bytes):
            if path == "/api/tags":
                return {"models": [{"name": tag, "digest": prefix + "a" * 52}]}
            return {"message": {"content": "x" * (1024 * 1024 + 1)}}
        with patch.object(router, "_request", side_effect=fake_request):
            with self.assertRaises(ModelInvalidResponse):
                await router.generate("general", [{"role": "user", "content": "hello"}])

    async def test_concurrency_saturation_fails_fast(self) -> None:
        router = OllamaRouter("http://127.0.0.1:11434", max_concurrent=1)
        self.assertTrue(router._slots.acquire(blocking=False))
        try:
            with self.assertRaises(ModelBusy):
                await router.generate("general", [{"role": "user", "content": "hello"}])
        finally:
            router._slots.release()


if __name__ == "__main__":
    unittest.main()
