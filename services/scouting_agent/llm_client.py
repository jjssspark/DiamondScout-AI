"""Ollama(/api/chat)와 Groq(OpenAI 호환) 도구 호출을 같은 모양으로 감싼다."""

import json
import math
import os
from dataclasses import dataclass, field

import requests

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
AGENT_MODEL = "openai/gpt-oss-120b"  # 도구 선택 시험 20문항 중 20개 (output/metrics/tool_selection_v2.xlsx)
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


class LLMError(RuntimeError):
    pass


class LLMRateLimitError(LLMError):
    """무료 한도에 걸림. retry_after초 뒤에 다시 부를 수 있다."""

    def __init__(self, message: str, retry_after: float):
        super().__init__(message)
        self.retry_after = retry_after


class LLMToolCallError(LLMError):
    """LLM이 선택지에 없는 도구나 값을 불러서 Groq 서버가 거절함."""


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict


@dataclass
class LLMReply:
    text: str
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMClient:
    def __init__(self, backend: str, model: str, timeout: float = 25):
        if backend not in ("ollama", "groq"):
            raise ValueError(f"지원하지 않는 backend: {backend}")
        self.backend = backend
        self.model = model
        self.timeout = timeout

    def chat(self, messages: list[dict], tools: list[dict] | None = None, timeout: float | None = None) -> LLMReply:
        if self.backend == "groq":
            api_key = os.environ.get("GROQ_API_KEY", "").strip()  # import 시점이 아니라 호출 시점에 읽는다
            if not api_key:
                raise LLMError("GROQ_API_KEY가 없음")
            url = GROQ_URL
            headers = {"Authorization": f"Bearer {api_key}"}
            body = {"model": self.model, "messages": messages, "temperature": 0}
            if self.model.startswith("openai/gpt-oss"):
                body["reasoning_effort"] = "low"  # 생각하는 글도 무료 한도(분당 토큰)를 쓴다
        else:
            url = f"{OLLAMA_HOST}/api/chat"
            headers = None
            body = {"model": self.model, "messages": messages, "stream": False,
                    "options": {"temperature": 0}}
        if tools:
            body["tools"] = tools
        try:
            resp = requests.post(url, json=body, headers=headers, timeout=min(timeout or self.timeout, self.timeout))
            if resp.status_code == 429:
                _raise_rate_limit(self.backend, resp.headers.get("retry-after", ""))
            if resp.status_code == 400 and _is_tool_call_error(resp):
                raise LLMToolCallError("선택지에 없는 도구나 값을 부름")
            resp.raise_for_status()
            payload = resp.json()
        except (requests.RequestException, ValueError) as exc:
            # 예외 문구에는 요청 헤더(키)가 섞일 수 있어 종류와 상태 코드만 남긴다
            status = getattr(getattr(exc, "response", None), "status_code", "")
            raise LLMError(f"{self.backend} 호출 실패: {type(exc).__name__} {status}".rstrip()) from None
        return self._parse(payload)

    def _parse(self, payload: dict) -> LLMReply:
        try:
            message = payload["choices"][0]["message"] if self.backend == "groq" else payload["message"]
            text = message.get("content") or ""
            calls = []
            for i, raw in enumerate(message.get("tool_calls") or []):
                fn = raw["function"]
                args = fn.get("arguments") or {}
                if isinstance(args, str):  # Groq는 인자를 JSON 문자열로 준다
                    args = json.loads(args) if args.strip() else {}
                if not isinstance(args, dict):
                    raise ValueError("arguments가 객체가 아님")
                calls.append(ToolCall(raw.get("id") or f"call_{i}", fn["name"], args))
        except (KeyError, IndexError, TypeError, ValueError, AttributeError) as exc:
            raise LLMError(f"{self.backend} 응답을 해석하지 못함: {exc}") from exc
        return LLMReply(text, calls)


def groq_from_env() -> LLMClient | None:
    """키가 없으면 None. 그러면 에이전트는 LLM 없이 기본 리포트를 낸다."""
    return LLMClient("groq", AGENT_MODEL) if os.environ.get("GROQ_API_KEY", "").strip() else None


def _raise_rate_limit(backend: str, retry_after: str) -> None:
    message = f"{backend} 사용 한도 초과"
    try:
        seconds = float(retry_after)
    except ValueError:  # 초가 아니라 날짜로 오거나 아예 없을 수 있다
        raise LLMError(message) from None
    if not math.isfinite(seconds) or seconds < 0:
        raise LLMError(message)
    raise LLMRateLimitError(message, seconds)


def _is_tool_call_error(resp: requests.Response) -> bool:
    try:
        return resp.json()["error"]["code"] == "tool_use_failed"
    except (ValueError, KeyError, TypeError):
        return False
