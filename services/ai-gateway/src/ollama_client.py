import httpx
import json
from typing import Optional, Dict, Any, List
from .config import get_settings

settings = get_settings()


class OllamaClient:
    def __init__(self):
        self.base_url = settings.ollama_url
        self.model = settings.llm_model
        self.timeout = settings.ai_gateway_timeout_seconds

    async def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_tokens: int = 4096,
        temperature: float = 0.3,
        format: Optional[str] = None,
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            payload = {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "num_predict": max_tokens,
                    "temperature": temperature,
                },
            }

            if system_prompt:
                payload["system"] = system_prompt

            if format:
                payload["format"] = format

            try:
                response = await client.post(
                    f"{self.base_url}/api/generate",
                    json=payload,
                )
                response.raise_for_status()
                return response.json()
            except httpx.RequestError as e:
                return {
                    "error": str(e),
                    "response": "I'm sorry, I'm having trouble connecting to the AI service. Please try again later.",
                }

    async def chat(
        self,
        messages: List[Dict[str, str]],
        max_tokens: int = 4096,
        temperature: float = 0.3,
    ) -> Dict[str, Any]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            payload = {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "options": {
                    "num_predict": max_tokens,
                    "temperature": temperature,
                },
            }

            try:
                response = await client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )
                response.raise_for_status()
                return response.json()
            except httpx.RequestError as e:
                return {
                    "error": str(e),
                    "message": {
                        "content": "I'm sorry, I'm having trouble connecting to the AI service. Please try again later."
                    },
                }

    async def health_check(self) -> bool:
        async with httpx.AsyncClient(timeout=5) as client:
            try:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
            except httpx.RequestError:
                return False


ollama_client = OllamaClient()
