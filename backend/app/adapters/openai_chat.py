"""Server-side OpenAI client for structured routing, drafting and review."""

from dataclasses import dataclass, field
import json
import os
from typing import TypeVar

from dotenv import dotenv_values
import httpx2 as httpx
from pydantic import BaseModel

from backend.app.domain.live_snapshot import ROOT

Output = TypeVar('Output', bound=BaseModel)


def bounded(values, name, default, convert, lower, upper):
    try:
        value = convert(values.get(name) or default)
        if lower <= value <= upper:
            return value
    except ValueError:
        pass
    raise ValueError(f'{name} must be between {lower} and {upper}')


@dataclass(frozen=True)
class OpenAISettings:
    key: str = field(repr=False)
    model: str = 'gpt-5.4-mini'
    suggestions: bool = True
    suggestion_count: int = 3
    top_k: int = 15
    max_tokens: int = 2048
    top_p: float = 1.0
    temperature: float = 0.2

    @classmethod
    def load(cls):
        values = {**dotenv_values(ROOT / '.env', interpolate=False), **os.environ}
        key = (values.get('OPENAI_API_KEY') or '').strip()
        if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
            raise ValueError('Set OPENAI_API_KEY in the root .env before starting OpenAI chat')
        suggestions = (values.get('SUGGESTION_QUESTIONS') or 'true').strip().lower()
        if suggestions not in {'true', 'false'}:
            raise ValueError('SUGGESTION_QUESTIONS must be True or False')
        model = (values.get('OPENAI_CHAT_MODEL') or 'gpt-5.4-mini').strip()
        if model not in {'gpt-5.4-mini', 'gpt-5.4-mini-2026-03-17',
                         'gpt-5.4-nano', 'gpt-5.4-nano-2026-03-17'}:
            raise ValueError('OPENAI_CHAT_MODEL must be a supported GPT-5.4 mini or nano model')
        return cls(
            key=key, model=model, suggestions=suggestions == 'true',
            suggestion_count=bounded(values, 'SUGGESTION_QUESTIONS_COUNT', 3, int, 0, 10),
            top_k=bounded(values, 'RAG_TOP_K', 15, int, 1, 32),
            max_tokens=bounded(values, 'MAX_OUTPUT_TOKENS', 2048, int, 256, 4096),
            top_p=bounded(values, 'RAG_TOP_P', 1.0, float, 0, 1),
            temperature=bounded(values, 'TEMPERATURE', 0.2, float, 0, 2),
        )


class OpenAIChat:
    def __init__(self, settings: OpenAISettings, *, send=httpx.post):
        self.settings = settings
        self.send = send

    def complete(self, prompt: str, data: dict, output: type[Output], *, draft=False) -> Output:
        settings = self.settings
        schema = output.model_json_schema()
        # Structured Outputs requires every property to be present. The plan
        # model's default preserves compatibility with local fixture callers.
        schema['required'] = list(schema['properties'])
        body = {
            'model': settings.model,
            'messages': [{'role': 'system', 'content': prompt},
                         {'role': 'user', 'content': json.dumps(data, ensure_ascii=False)}],
            'reasoning_effort': 'none', 'store': False,
            'temperature': settings.temperature if draft else 0,
            'top_p': settings.top_p if draft else 1,
            'max_completion_tokens': settings.max_tokens if draft else (1200 if output.__name__.endswith('SearchPlan') else 384),
            'response_format': {'type': 'json_schema', 'json_schema': {
                'name': output.__name__, 'strict': True, 'schema': schema,
            }},
        }
        try:
            response = self.send('https://api.openai.com/v1/chat/completions', json=body,
                                 headers={'Authorization': f'Bearer {settings.key}'},
                                 timeout=httpx.Timeout(25, connect=5), follow_redirects=False)
            response.raise_for_status()
            choice = response.json()['choices'][0]
            if choice['finish_reason'] != 'stop' or choice['message'].get('refusal'):
                raise ValueError('No complete model result')
            return output.model_validate_json(choice['message']['content'])
        except (httpx.HTTPError, ValueError, IndexError, KeyError, TypeError):
            raise RuntimeError('OpenAI could not return a valid response') from None
