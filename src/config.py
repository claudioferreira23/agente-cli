import os

from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
LLM_MODEL = os.getenv("LLM_MODEL") or "openai/gpt-oss-120b"
LLM_REASONING_EFFORT = os.getenv("LLM_REASONING_EFFORT") or "low"
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE") or 0)

# Proteções do loop
MAX_ITERACOES = int(os.getenv("MAX_ITERACOES") or 5)
MAX_CHARS_TOOL = int(os.getenv("MAX_CHARS_TOOL") or 4000)
MAX_TENTATIVAS_429 = int(os.getenv("MAX_TENTATIVAS_429") or 3)

if not GROQ_API_KEY:
    raise RuntimeError("GROQ_API_KEY não definida. Copie .env.example para .env e preencha.")