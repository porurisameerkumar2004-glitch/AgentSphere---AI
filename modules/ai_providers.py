

from google import genai
from google.genai import types
from openai import OpenAI

from config import get_gemini_api_key, get_grok_api_key


DEFAULT_SYSTEM_INSTRUCTION = (
    "You are AgentSphere AI, a practical business and financial advisor. "
    "Answer accurately using only the supplied business information."
)


def mask_api_key(key):
    """Return a masked display string showing only the last 4 characters."""
    if not key:
        return ""
    if len(key) <= 4:
        return "•" * len(key)
    return "•" * 8 + key[-4:]


def get_ai_provider_status():
    """Return configuration status and masked hints for Gemini and Grok."""
    gemini_key = get_gemini_api_key()
    grok_key = get_grok_api_key()
    return {
        "gemini_configured": bool(gemini_key),
        "grok_configured": bool(grok_key),
        "gemini_hint": mask_api_key(gemini_key),
        "grok_hint": mask_api_key(grok_key),
        "any_configured": bool(gemini_key or grok_key),
    }


# -----------------------------------------
# GEMINI AI PROVIDER
# -----------------------------------------

GEMINI_MODELS = ("gemini-3.5-flash", "gemini-3.5-flash-lite")


def ask_gemini(prompt, system_instruction=None):

    api_key = get_gemini_api_key()

    if not api_key:
        raise RuntimeError(
            "Gemini API key is not configured."
        )

    client = genai.Client(api_key=api_key)

    config_kwargs = {"temperature": 0.3}
    if system_instruction:
        config_kwargs["system_instruction"] = system_instruction

    last_error = None
    for model_name in GEMINI_MODELS:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(**config_kwargs),
            )
            answer = getattr(response, "text", None)
            if answer and answer.strip():
                return answer.strip()
            last_error = RuntimeError(f"Gemini ({model_name}) returned an empty response.")
        except Exception as error:
            last_error = error

    raise last_error or RuntimeError("Gemini returned an empty response.")


# -----------------------------------------
# GROK (xAI) / GROQ AI PROVIDER
# -----------------------------------------

GROQ_MODELS = ("qwen/qwen3.8-27b", "openai/gpt-oss-120b")


def ask_grok(prompt, system_instruction=None):

    api_key = get_grok_api_key()

    if not api_key:
        raise RuntimeError(
            "Grok/Groq API key is not configured."
        )

    is_groq_key = api_key.startswith("gsk_")
    base_url = "https://api.groq.com/openai/v1" if is_groq_key else "https://api.x.ai/v1"
    models_to_try = GROQ_MODELS if is_groq_key else ("grok-3",)

    client = OpenAI(
        api_key=api_key,
        base_url=base_url,
        timeout=30.0,
        max_retries=0
    )

    last_error = None
    for model_name in models_to_try:
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {
                        "role": "system",
                        "content": system_instruction or DEFAULT_SYSTEM_INSTRUCTION,
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.3
            )
            answer = response.choices[0].message.content
            if answer and answer.strip():
                return answer.strip()
            last_error = RuntimeError(f"{model_name} returned an empty response.")
        except Exception as error:
            last_error = error

    raise last_error or RuntimeError("Grok/Groq returned an empty response.")


# -----------------------------------------
# AI PROVIDER MANAGEMENT
# GEMINI FIRST, GROK SECOND (OR EXPLICIT)
# -----------------------------------------

def ask_ai(prompt, provider="auto", system_instruction=None):

    normalized = (provider or "auto").strip().lower()
    if normalized not in {"auto", "gemini", "grok"}:
        normalized = "auto"

    if normalized == "gemini":
        providers = [("Gemini", ask_gemini)]
    elif normalized == "grok":
        providers = [("Grok", ask_grok)]
    else:
        providers = [("Gemini", ask_gemini), ("Grok", ask_grok)]

    errors = []

    for label, fn in providers:
        try:
            answer = fn(prompt, system_instruction=system_instruction)
            return {
                "success": True,
                "provider": label,
                "answer": answer
            }
        except Exception as error:
            errors.append(f"{label}: {error}")

    status = get_ai_provider_status()
    if not status["any_configured"]:
        user_message = (
            "No AI API keys are configured yet. "
            "Add your Gemini or Grok API key in Settings (or .env) to enable AI responses."
        )
    else:
        user_message = (
            "Unable to reach the selected AI provider(s). "
            + "; ".join(errors)
        )

    return {
        "success": False,
        "provider": None,
        "answer": user_message,
        "errors": errors
    }
