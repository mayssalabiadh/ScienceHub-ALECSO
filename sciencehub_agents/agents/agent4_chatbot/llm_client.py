"""
LLM Client — Ollama (local, streaming, multi-utilisateurs simultanés)
ScienceHub ALECSO — Agent 4
"""
import json
import threading
import requests
from typing import Generator, Dict, Any
from loguru import logger


# Sessions HTTP isolées par thread (thread-local storage)
_thread_local = threading.local()


def _get_session() -> requests.Session:
    """
    Retourne la session HTTP propre au thread courant.
    Chaque thread Streamlit obtient sa propre session → pas de blocage mutuel.
    """
    if not hasattr(_thread_local, "session") or _thread_local.session is None:
        session = requests.Session()
        # Keep-alive désactivé : évite que les connexions soient réutilisées
        # entre requêtes de threads différents
        session.headers.update({"Connection": "close"})
        _thread_local.session = session
    return _thread_local.session


class OllamaClient:
    """
    Client HTTP léger pour Ollama — thread-safe et concurrent.

    Prérequis Ollama pour la vraie parallélisation :
        export OLLAMA_NUM_PARALLEL=4
        ollama serve
    Ou sous Windows (PowerShell) :
        $env:OLLAMA_NUM_PARALLEL=4; ollama serve
    """

    def __init__(
        self,
        model: str,
        base_url: str,
        temperature: float,
        max_tokens: int,
        num_ctx: int,
        timeout: int,
        stop_sequences: list = None,
    ):
        self.model          = model
        self.base_url       = base_url.rstrip("/")
        self.temperature    = temperature
        self.max_tokens     = max_tokens
        self.num_ctx        = num_ctx
        self.timeout        = timeout
        self.stop_sequences = stop_sequences or ["---", "\n\nQuestion:", "\n\nQ:"]

    # ------------------------------------------------------------------ #
    #  Disponibilité                                                       #
    # ------------------------------------------------------------------ #
    def is_available(self) -> bool:
        """Vérifie qu'Ollama répond (timeout court pour ne pas bloquer l'UI)."""
        try:
            r = _get_session().get(f"{self.base_url}/api/tags", timeout=3)
            return r.status_code == 200
        except Exception:
            return False

    # ------------------------------------------------------------------ #
    #  Streaming (principal — chaque appel = thread indépendant)          #
    # ------------------------------------------------------------------ #
    def chat_stream(self, prompt: str) -> Generator[str, None, None]:
        """
        Génère les tokens un par un via streaming NDJSON.
        Compatible avec st.write_stream() de Streamlit.

        Chaque appel utilise la session HTTP du thread courant →
        plusieurs utilisateurs peuvent streamer simultanément sans se bloquer.
        """
        payload: Dict[str, Any] = {
            "model":  self.model,
            "prompt": prompt,
            "stream": True,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "num_ctx":     self.num_ctx,
                "stop":        self.stop_sequences,
            },
        }

        session = _get_session()
        try:
            with session.post(
                f"{self.base_url}/api/generate",
                json=payload,
                stream=True,
                timeout=self.timeout,
            ) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    token = chunk.get("response", "")
                    if token:
                        yield token
                    if chunk.get("done"):
                        break

        except requests.exceptions.ConnectionError:
            yield (
                "\n\n⚠️ **Ollama non disponible.**\n"
                "Lancez-le avec la commande :\n"
                "```bash\n"
                "OLLAMA_NUM_PARALLEL=4 ollama serve\n"
                "ollama pull mistral\n"
                "```"
            )
        except requests.exceptions.Timeout:
            yield f"\n\n⚠️ **Timeout** ({self.timeout}s dépassé). Essayez une question plus courte."
        except Exception as e:
            logger.error(f"[LLM] Erreur streaming thread={threading.current_thread().name}: {e}")
            yield f"\n\n⚠️ Erreur modèle : {e}"

    # ------------------------------------------------------------------ #
    #  Appel non-streaming (suggestions de suivi)                         #
    # ------------------------------------------------------------------ #
    def chat(self, prompt: str) -> str:
        """Appel bloquant — uniquement pour les questions de suivi."""
        return "".join(self.chat_stream(prompt))