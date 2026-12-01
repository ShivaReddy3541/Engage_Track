import os
from langchain_ollama import ChatOllama
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

_CORE_API_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(_CORE_API_DIR, '.env'))

def _use_cloud_gemini() -> bool:
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if provider == "gemini":
        return True
    if provider == "ollama":
        return False
    return bool(os.getenv("RENDER") and os.getenv("GEMINI_API_KEY"))

def get_llm(model_name: str = "llama3", temperature: float = 0.2):
    """
    Returns an initialized LangChain model.
    Uses Gemini in cloud deployments (when RENDER or LLM_PROVIDER=gemini is set) and local Ollama otherwise.
    """
    if _use_cloud_gemini():
        return ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_CHAT_MODEL", "gemini-1.5-flash"),
            google_api_key=os.environ.get("GEMINI_API_KEY"),
            temperature=temperature,
        )
    return ChatOllama(
        model=model_name,
        temperature=temperature,
        base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )

def get_vision_llm(temperature: float = 0.0):
    """
    Returns the pro model for vision and complex multimodal tasks.
    """
    if _use_cloud_gemini():
        return ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_VISION_MODEL", "gemini-1.5-flash"),
            google_api_key=os.environ.get("GEMINI_API_KEY"),
            temperature=temperature,
        )
    return get_llm(model_name="llava", temperature=temperature)
