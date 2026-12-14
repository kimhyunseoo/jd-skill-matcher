"""NVIDIA NIM 클라이언트 (OpenAI 호환). 모든 LLM·임베딩 호출은 여기를 거친다 (CLAUDE.md §5).

- 같은 입력(모델·메시지·스키마·온도)이면 data/cache/llm/ 의 결과를 재사용한다.
- 임베딩은 텍스트 단위로 data/cache/emb/ 에 캐시한다.
- 백엔드(D-023): config `llm.backend` (ollama | nim), 환경변수 JDM_LLM_BACKEND 가 우선.
- 구조화 출력: 백엔드 설정 `structured` 가 "nvext"면 NIM guided_json, "response_format"이면 OpenAI json_schema 방식.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Optional

from ..config import path_of, secret


def _hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:32]


def parse_json_text(text: str) -> Any:
    """모델 응답에서 JSON을 꺼낸다. ```json 코드블록이 섞여 와도 처리."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return json.loads(m.group(1) if m else text)


class LLMClient:
    def __init__(
        self,
        cfg: dict,
        *,
        backend: Optional[str] = None,
        api_key: Optional[str] = None,
        use_cache: bool = True,
        sdk: Any = None,
    ):
        llm = cfg["llm"]
        self.backend: str = backend or os.getenv("JDM_LLM_BACKEND") or llm["backend"]
        b = llm["backends"][self.backend]
        self.chat_model: str = b["chat_model"]
        self.embed_model: str = b["embed_model"]
        self.structured: str = b.get("structured", "response_format")
        self.temperature: float = llm.get("temperature", 0)
        self.batch_size: int = llm.get("embed_batch_size", 32)
        self.use_cache = use_cache
        self.cache_dir = path_of(cfg, "cache_dir")
        self.calls = {"chat": 0, "chat_cached": 0, "embed": 0, "embed_cached": 0}
        if sdk is not None:          # 테스트용 주입
            self._sdk = sdk
        else:
            from openai import OpenAI

            key_env = b.get("api_key_env")
            self._sdk = OpenAI(
                base_url=b["base_url"],
                api_key=api_key or (secret(key_env) if key_env else "local"),
                timeout=llm.get("timeout_s", 60),
                max_retries=llm.get("max_retries", 2),
            )

    # ---------- chat ----------
    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        json_schema: Optional[dict] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: int = 4096,
    ) -> str:
        """응답 텍스트를 돌려준다. json_schema 를 주면 그 스키마로 출력을 제한한다."""
        model = model or self.chat_model
        temperature = self.temperature if temperature is None else temperature
        key = _hash({"k": "chat", "b": self.backend, "m": model, "msg": messages, "s": json_schema, "t": temperature, "mt": max_tokens})
        cache_file = self.cache_dir / "llm" / f"{key}.json"
        if self.use_cache and cache_file.exists():
            self.calls["chat_cached"] += 1
            return json.loads(cache_file.read_text(encoding="utf-8"))["content"]

        kwargs: dict[str, Any] = dict(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
        if json_schema is not None:
            if self.structured == "response_format":
                kwargs["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {"name": "output", "schema": json_schema},
                }
            else:
                kwargs["extra_body"] = {"nvext": {"guided_json": json_schema}}
        resp = self._sdk.chat.completions.create(**kwargs)
        content = resp.choices[0].message.content or ""
        self.calls["chat"] += 1
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps({"model": model, "content": content}, ensure_ascii=False), encoding="utf-8")
        return content

    def chat_json(self, messages: list[dict[str, str]], *, json_schema: Optional[dict] = None, **kw: Any) -> Any:
        """chat + JSON 파싱. 검증(Pydantic)은 호출하는 쪽에서 한다."""
        return parse_json_text(self.chat(messages, json_schema=json_schema, **kw))

    # ---------- embedding ----------
    def embed(self, texts: list[str], *, input_type: Optional[str] = None, model: Optional[str] = None) -> list[list[float]]:
        """texts 순서대로 벡터를 돌려준다. input_type: 'query' | 'passage' (모델이 지원할 때만)."""
        model = model or self.embed_model
        out: list[Optional[list[float]]] = [None] * len(texts)
        todo: list[int] = []
        folder = self.cache_dir / "emb" / re.sub(r"[^\w.-]", "_", f"{self.backend}_{model}")
        for i, t in enumerate(texts):
            f = folder / f"{_hash({'t': t, 'it': input_type})}.json"
            if self.use_cache and f.exists():
                out[i] = json.loads(f.read_text(encoding="utf-8"))
                self.calls["embed_cached"] += 1
            else:
                todo.append(i)
        folder.mkdir(parents=True, exist_ok=True)
        for start in range(0, len(todo), self.batch_size):
            idx = todo[start : start + self.batch_size]
            extra = {"input_type": input_type, "truncate": "END"} if input_type else None
            resp = self._sdk.embeddings.create(
                model=model, input=[texts[i] for i in idx], encoding_format="float", extra_body=extra
            )
            self.calls["embed"] += 1
            for i, d in zip(idx, sorted(resp.data, key=lambda d: d.index)):
                out[i] = list(d.embedding)
                f = folder / f"{_hash({'t': texts[i], 'it': input_type})}.json"
                f.write_text(json.dumps(out[i]), encoding="utf-8")
        return [v for v in out if v is not None]
