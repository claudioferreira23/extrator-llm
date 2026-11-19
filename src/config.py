import os
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
MODEL = os.getenv("LLM_MODEL") or "openai/gpt-oss-120b"
REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT") or "low"

if not GROQ_API_KEY:
    raise RuntimeError("Defina GROQ_API_KEY no arquivo .env")