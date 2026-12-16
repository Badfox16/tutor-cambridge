import io
import unittest
from unittest import mock

from harness import config, llm

SSE = b"""data: {"choices":[{"delta":{"reasoning_content":"hmm"}}]}

data: {"choices":[{"delta":{"content":"Point 1: "}}]}
data: {"choices":[{"delta":{"content":"1"},"finish_reason":"stop"}]}
data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":7}}
data: [DONE]
"""


class LiteLLMTest(unittest.TestCase):
    def test_routing(self):
        self.assertTrue(llm.is_remote("together_ai/zai-org/GLM-5.3-Flash"))
        self.assertTrue(llm.is_remote("litellm/gemma4-e4b"))
        self.assertFalse(llm.is_remote("qwen3.5:9b"))

    def test_litellm_alias_sends_exact_model_id(self):
        import json
        sent = []

        def fake(req, timeout):
            sent.append(json.loads(req.data))
            return io.BytesIO(SSE)

        with mock.patch.object(config, "LITELLM_KEY", "k"), \
             mock.patch("urllib.request.urlopen", fake):
            llm.chat("x", model="litellm/gemma4-e4b")

        self.assertEqual(sent[0]["model"], "gemma4-e4b")

    def test_empty_litellm_alias_is_rejected(self):
        with self.assertRaisesRegex(llm.LLMError, "model ID missing"):
            llm.chat("x", model="litellm/")

    def test_stream_parse(self):
        with mock.patch.object(config, "LITELLM_KEY", "k"), \
             mock.patch("urllib.request.urlopen", return_value=io.BytesIO(SSE)):
            out = llm.chat("x", model="together_ai/m")
        self.assertEqual(out["text"], "Point 1: 1")
        self.assertEqual(out["thinking_chars"], 3)
        self.assertEqual((out["prompt_tokens"], out["gen_tokens"]), (12, 7))
        self.assertFalse(out["cut_off"])
        self.assertIsNotNone(out["ttft_ms"])

    def test_think_flag_in_body(self):
        import json
        sent = []

        def fake(req, timeout):
            sent.append(json.loads(req.data))
            return io.BytesIO(SSE)

        with mock.patch.object(config, "LITELLM_KEY", "k"), mock.patch("urllib.request.urlopen", fake):
            llm.chat("x", model="together_ai/m", think=False)
            llm.chat("x", model="together_ai/m", think=True)
        self.assertEqual(sent[0]["chat_template_kwargs"], {"enable_thinking": False})
        self.assertNotIn("chat_template_kwargs", sent[1])

    def test_missing_key(self):
        with mock.patch.object(config, "LITELLM_KEY", ""):
            self.assertRaises(llm.LLMError, llm.chat, "x", model="together_ai/m")


if __name__ == "__main__":
    unittest.main()
