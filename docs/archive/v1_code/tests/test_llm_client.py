from types import SimpleNamespace as NS

from jdmatch.llm.client import LLMClient, parse_json_text


class FakeSDK:
    def __init__(self):
        self.chat_kwargs = []
        self.embed_inputs = []
        self.chat = NS(completions=NS(create=self._chat))
        self.embeddings = NS(create=self._embed)

    def _chat(self, **kw):
        self.chat_kwargs.append(kw)
        return NS(choices=[NS(message=NS(content='```json\n{"a": 1}\n```'))])

    def _embed(self, model, input, encoding_format, extra_body):
        self.embed_inputs.append(list(input))
        return NS(data=[NS(index=i, embedding=[float(len(t)), 1.0]) for i, t in enumerate(input)])


def test_nim_uses_guided_json(cfg):
    sdk = FakeSDK()
    LLMClient(cfg, backend="nim", sdk=sdk).chat([{"role": "user", "content": "x"}], json_schema={"type": "object"})
    assert sdk.chat_kwargs[0]["extra_body"] == {"nvext": {"guided_json": {"type": "object"}}}


def test_backend_env_override(cfg, monkeypatch):
    monkeypatch.setenv("JDM_LLM_BACKEND", "nim")
    assert LLMClient(cfg, sdk=FakeSDK()).backend == "nim"
    monkeypatch.delenv("JDM_LLM_BACKEND")
    assert LLMClient(cfg, sdk=FakeSDK()).backend == "ollama"


def test_chat_json_cache_and_response_format(cfg):
    sdk = FakeSDK()
    c = LLMClient(cfg, backend="ollama", sdk=sdk)
    msgs = [{"role": "user", "content": "hi"}]
    assert c.chat_json(msgs, json_schema={"type": "object"}) == {"a": 1}
    assert c.chat_json(msgs, json_schema={"type": "object"}) == {"a": 1}
    assert len(sdk.chat_kwargs) == 1 and c.calls["chat_cached"] == 1
    assert sdk.chat_kwargs[0]["response_format"]["json_schema"]["schema"] == {"type": "object"}
    assert sdk.chat_kwargs[0]["temperature"] == 0


def test_embed_caches_per_text(cfg):
    sdk = FakeSDK()
    c = LLMClient(cfg, sdk=sdk)
    assert c.embed(["ab", "c"]) == [[2.0, 1.0], [1.0, 1.0]]
    assert c.embed(["c", "xyz"]) == [[1.0, 1.0], [3.0, 1.0]]
    assert sdk.embed_inputs == [["ab", "c"], ["xyz"]]


def test_parse_json_text_plain():
    assert parse_json_text('{"x": [1]}') == {"x": [1]}
