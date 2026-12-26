"""Transport de génération. Seul le serveur choisit le fournisseur."""
import os

import httpx
from dotenv import dotenv_values

from app.settings import MODEL, OPTIONS, ROOT

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_DEFAULT = "openai/gpt-oss-20b"


class LLM:
    def __init__(self, env_file=ROOT / ".env", *, provider=None):
        values = dotenv_values(env_file, interpolate=False)

        def setting(name, default=""):
            return (os.environ.get(name, values.get(name, default)) or "").strip()

        self.provider = provider if provider is not None else setting("LLM_PROVIDER", "ollama").lower()
        if self.provider == "ollama":
            self.url, self.model, self.options = OLLAMA_URL, MODEL, OPTIONS
        elif self.provider == "groq":
            self._key = setting("GROQ_API_KEY")
            if not self._key or not self._key.isascii() or any(c.isspace() for c in self._key):
                raise ValueError("GROQ_API_KEY absente ou invalide.")
            self.url = GROQ_URL
            self.model = setting("GROQ_MODEL") or GROQ_DEFAULT
            self.options = {"temperature": 0, "max_completion_tokens": 384}
            if self.model.startswith("openai/gpt-oss-"):
                self.options.update(reasoning_effort="low", include_reasoning=False)
        else:
            raise ValueError("LLM_PROVIDER doit valoir ollama ou groq.")

    def generate(self, messages, schema):
        body = {"model": self.model, "messages": messages, "stream": False}
        headers = {}
        if self.provider == "groq":
            headers["Authorization"] = f"Bearer {self._key}"
            body.update(self.options, response_format={
                "type": "json_schema",
                "json_schema": {"name": "extrait", "strict": True, "schema": schema},
            })
        else:
            body.update(format=schema, options=self.options)

        with httpx.Client(trust_env=False, timeout=90) as client:
            response = client.post(self.url, headers=headers, json=body)
            payload = response.raise_for_status().json()

        if self.provider == "groq":
            choice, = payload["choices"]
            if choice["finish_reason"] != "stop" or choice["message"].get("refusal"):
                raise ValueError("Génération incomplète.")
            return choice["message"]["content"]
        if payload.get("done") is not True or payload.get("done_reason") == "length":
            raise ValueError("Génération incomplète.")
        return payload["message"]["content"]
