"""
Standalone AgentField Shim

Drop-in replacement for the agentfield Agent class that routes AI calls
directly through LiteLLM without needing the AgentField server.
"""

import asyncio
import json
import os
import re
from typing import Any, Callable, Dict, List, Optional, Type, Union

import litellm
from pydantic import BaseModel

# Silence litellm's verbose logging
litellm.suppress_debug_info = True


class AIConfig:
    """Standalone replacement for agentfield.AIConfig."""

    def __init__(
        self,
        model: str = "openrouter/deepseek/deepseek-chat-v3.1",
        temperature: float = 0.6,
        max_tokens: int = 8192,
        litellm_params: Optional[dict] = None,
        **kwargs,
    ):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.litellm_params = litellm_params or {}

    def copy(self, deep=False):
        return AIConfig(
            model=self.model,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            litellm_params=dict(self.litellm_params),
        )


class StandaloneAgent:
    """
    Standalone replacement for agentfield.Agent.

    Provides app.ai(), app.note(), @app.reasoner() that work
    without any AgentField server connection.
    """

    def __init__(
        self,
        node_id: str = "standalone",
        ai_config: Optional[AIConfig] = None,
        note_callback: Optional[Callable[[str], None]] = None,
        **kwargs,  # absorb agentfield_server, version, dev_mode, etc.
    ):
        self.node_id = node_id
        self.ai_config = ai_config or AIConfig()
        self._note_callback = note_callback or (lambda msg: print(f"[NOTE] {msg}"))

    def set_note_callback(self, callback: Callable[[str], None]):
        """Set a callback for note() messages (used by GUI)."""
        self._note_callback = callback

    def note(self, message: str, **kwargs):
        """Log a status message."""
        self._note_callback(message)

    def reasoner(self, *args, **kwargs):
        """Decorator that registers a function as a reasoner (no-op in standalone mode)."""
        def decorator(func):
            return func
        return decorator

    def skill(self, *args, **kwargs):
        """Decorator that registers a function as a skill (no-op in standalone mode)."""
        def decorator(func):
            return func
        return decorator

    async def ai(
        self,
        *args,
        system: Optional[str] = None,
        user: Optional[str] = None,
        schema: Optional[Type[BaseModel]] = None,
        model: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: Optional[bool] = None,
        response_format=None,
        **kwargs,
    ) -> Any:
        """
        Make an LLM call via LiteLLM.

        Supports structured output via Pydantic schema, just like agentfield.
        """
        config = self.ai_config

        effective_model = model or config.model
        effective_temp = temperature if temperature is not None else config.temperature
        effective_max_tokens = max_tokens or config.max_tokens

        # Build messages
        messages = []

        if schema:
            try:
                schema_dict = schema.model_json_schema()
                schema_json = json.dumps(schema_dict, indent=2)
            except Exception:
                schema_json = str(schema)

            schema_instruction = (
                "IMPORTANT: You must exactly adhere to the output schema provided below. "
                "Do not add or omit any fields. Output must be valid JSON matching the schema. "
                "If a field is required in the schema, it must be present in the output. "
                "If a field is not in the schema, do NOT include it in the output. "
                "Here is the output schema you must follow:\n"
                f"{schema_json}\n"
                "Repeat: Output ONLY valid JSON matching the schema above. Do not include any extra text or explanation."
            )
            if system:
                system_prompt = f"{system}\n\n{schema_instruction}"
            else:
                system_prompt = schema_instruction
            messages.append({"role": "system", "content": system_prompt})
        else:
            if system:
                messages.append({"role": "system", "content": system})

        if user:
            messages.append({"role": "user", "content": user})
        elif args:
            text_parts = [str(a) for a in args if isinstance(a, str)]
            if text_parts:
                messages.append({"role": "user", "content": "\n".join(text_parts)})

        # Build litellm params
        litellm_params = {
            "model": effective_model,
            "messages": messages,
            "temperature": effective_temp,
            "max_tokens": effective_max_tokens,
            **config.litellm_params,
        }

        # Remove None values
        litellm_params = {k: v for k, v in litellm_params.items() if v is not None}

        if schema:
            litellm_params["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "schema": schema.model_json_schema(),
                    "name": schema.__name__,
                    "strict": True,
                },
            }

        # Remove extra kwargs that litellm doesn't understand
        for k in list(kwargs.keys()):
            if k in ("api_key",):
                if kwargs[k]:
                    litellm_params["api_key"] = kwargs[k]
            # Skip unknown kwargs silently

        max_parse_retries = 2
        last_error = None

        for attempt in range(max_parse_retries + 1):
            try:
                resp = await litellm.acompletion(**litellm_params)

                content = resp.choices[0].message.content

                if schema:
                    try:
                        json_data = json.loads(str(content))
                        return schema(**json_data)
                    except (json.JSONDecodeError, ValueError) as e:
                        # Try to extract JSON from the response
                        json_match = re.search(r"\{.*\}", str(content), re.DOTALL)
                        if json_match:
                            try:
                                json_data = json.loads(json_match.group())
                                return schema(**json_data)
                            except (json.JSONDecodeError, ValueError):
                                pass
                        last_error = e
                        if attempt < max_parse_retries:
                            continue
                        raise ValueError(f"Could not parse structured response: {content}")

                # Return plain text response
                return type("Response", (), {"text": content, "__str__": lambda self: self.text})()

            except Exception as e:
                last_error = e
                if attempt < max_parse_retries and schema:
                    continue
                raise

        raise last_error

    def serve(self, **kwargs):
        """No-op in standalone mode."""
        pass
