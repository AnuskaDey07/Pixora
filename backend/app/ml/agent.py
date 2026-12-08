# backend/app/ml/agent.py
import json
import logging
import os
from typing import Any

from groq import Groq
from app.ml.base import MLResult

log = logging.getLogger(__name__)

_client = None

def _load():
    global _client
    if _client is None:
        # Reads from the .env file
        api_key = os.getenv("PLANNER_API_KEY")
        if not api_key:
            raise ValueError("PLANNER_API_KEY is not set in .env")
        _client = Groq(api_key=api_key)
    return _client

def route_request(history: list[dict], prompt: str) -> MLResult:
    """Analyzes the user prompt and returns which tool to use."""
    try:
        client = _load()
        
        system_prompt = """
        You are an AI assistant for an image editing app called Pixora.
        Analyze the user's prompt and decide which tool to use.
        Return ONLY a valid JSON object. Do not add markdown or explanations.

        Available tools:
        - "img2img": Modify an existing image based on the prompt.
          params: {"prompt": "the new description", "strength": 0.6}
        - "generate": Create a brand new image from text.
          params: {"prompt": "the image description"}
        - "remove_bg": Remove the background from the current image.
        - "direct_reply": Just chat. Use this if the user says hello, asks a question, or doesn't want an edit.
          params: {"reply": "your text response"}

        Rules:
        - If the user wants to edit an image, use "img2img".
        - If they want a new image, use "generate".
        - If they ask for a background removal, use "remove_bg".
        - Otherwise, use "direct_reply".
        """
        
        # Format history for the LLM
        messages = [{"role": "system", "content": system_prompt}]
        for msg in history:
            messages.append({"role": msg["role"], "content": msg["content"]})
        
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            messages=messages,
            model=os.getenv("PLANNER_MODEL", "llama3-8b-8192"),
            temperature=0.1, # Keep it deterministic
            response_format={"type": "json_object"} # Force JSON output
        )

        result_text = response.choices[0].message.content
        result_json = json.loads(result_text)
        
        return MLResult(ok=True, output=result_json, meta={"model": "groq"})
        
    except Exception as e:
        log.error(f"Agent routing failed: {e}")
        # Fallback: just reply if the router fails
        return MLResult(
            ok=True, 
            output={"tool": "direct_reply", "params": {"reply": "I had trouble understanding that. Could you rephrase?"}},
            meta={"error": str(e)}
        )