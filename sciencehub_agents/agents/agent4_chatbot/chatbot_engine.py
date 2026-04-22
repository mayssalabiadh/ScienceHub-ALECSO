"""
ChatBot Engine — Orchestrateur RAG enrichi
ScienceHub ALECSO — Agent 4
"""
import os
import yaml
from typing import List, Dict, Generator, Optional
from loguru import logger

from .retriever import ArticleRetriever, _init_pool
from .llm_client import OllamaClient
from .query_parser import QueryParser


# ------------------------------------------------------------------ #
#  Prompts système par langue                                          #
# ------------------------------------------------------------------ #
SYSTEM_PROMPTS = {
    "fr": (
        "Tu es ScienceBot, assistant expert du corpus ScienceHub ALECSO "
        "({total} publications scientifiques, dont {arabic} arabophones, {year_min}–{year_max}).\n"
        "Réponds en FRANÇAIS, de façon précise et concise (150–250 mots).\n"
        "Cite les articles avec [1], [2]... Inclus des chiffres si pertinents.\n"
        "Si tu ne trouves pas l'information dans les documents, dis-le clairement."
    ),
    "en": (
        "You are ScienceBot, expert assistant for the ScienceHub ALECSO corpus "
        "({total} scientific publications, {arabic} Arabic-focused, {year_min}–{year_max}).\n"
        "Answer in ENGLISH, precisely and concisely (150–250 words).\n"
        "Cite articles as [1], [2]... Include figures where relevant.\n"
        "If the information is not in the documents, say so clearly."
    ),
    "ar": (
        "أنت ScienceBot، مساعد خبير في قاعدة بيانات ScienceHub ALECSO "
        "({total} منشور علمي، منها {arabic} باللغة العربية، {year_min}–{year_max}).\n"
        "أجب باللغة العربية بدقة وإيجاز (150–250 كلمة).\n"
        "اذكر المصادر هكذا [1]، [2]... وأدرج الأرقام عند الحاجة.\n"
        "إذا لم تجد المعلومة في الوثائق، صرّح بذلك بوضوح."
    ),
}

FOLLOW_UP_PROMPTS = {
    "fr": "Génère exactement 3 questions de suivi pertinentes, une par ligne, commençant par '- ' :",
    "en": "Generate exactly 3 relevant follow-up questions, one per line, starting with '- ':",
    "ar": "اقترح 3 أسئلة متابعة ذات صلة بالضبط، سطر واحد لكل سؤال، يبدأ بـ '- ':",
}


class ChatbotEngine:
    """Orchestrateur RAG : parse → retrieve+enrich → prompt → LLM stream → post-process."""

    def __init__(self, config_path: str = "config/agent4.yaml"):
        cfg = self._load_config(config_path)   # section 'chatbot' complète

        # Initialise le pool PostgreSQL depuis la config (une seule fois)
        _init_pool(cfg.get("database", {}))

        # Retriever — reçoit toute la config (zéro hardcode dedans)
        self.retriever = ArticleRetriever(config=cfg)

        # LLM client
        llm_cfg = cfg.get("llm", {})
        self.llm = OllamaClient(
            model          = llm_cfg.get("model",          "mistral:7b-instruct"),
            base_url       = llm_cfg.get("base_url",       "http://localhost:11434"),
            temperature    = llm_cfg.get("temperature",    0.3),
            max_tokens     = llm_cfg.get("max_tokens",     500),
            num_ctx        = llm_cfg.get("num_ctx",        4096),
            timeout        = llm_cfg.get("timeout",        60),
            stop_sequences = llm_cfg.get("stop_sequences", []),
        )

        self.parser        = QueryParser()
        self._stats_cache: Optional[Dict] = None

    # ------------------------------------------------------------------ #
    #  Pipeline principal (streaming)                                      #
    # ------------------------------------------------------------------ #
    def answer_stream(
        self,
        question: str,
        history: List[Dict],
    ) -> Generator[str, None, None]:
        """
        Pipeline RAG complet avec streaming.
        Thread-safe : chaque appel utilise sa propre session HTTP (threading.local).
        """
        parsed  = self.parser.parse(question, history)
        lang    = parsed["language"]
        filters = parsed["filters"]
        logger.info(
            f"[Engine] Q='{question[:60]}' | lang={lang} | intent={parsed['intent']}"
        )

        enriched = self.retriever.get_sources_enriched(question, filters)
        prompt   = self._build_prompt(question, enriched, history, lang)
        yield from self.llm.chat_stream(prompt)

    # ------------------------------------------------------------------ #
    #  Sources enrichies (pour l'UI)                                       #
    # ------------------------------------------------------------------ #
    def get_sources_enriched(self, question: str, history: List[Dict]) -> Dict:
        parsed = self.parser.parse(question, history)
        return self.retriever.get_sources_enriched(question, parsed["filters"])

    def get_sources(self, question: str, history: List[Dict]) -> List[Dict]:
        """Compatibilité ascendante."""
        return self.get_sources_enriched(question, history).get("articles", [])

    # ------------------------------------------------------------------ #
    #  Questions de suivi                                                  #
    # ------------------------------------------------------------------ #
    def get_follow_up(self, question: str, answer: str, lang: str) -> str:
        header = FOLLOW_UP_PROMPTS.get(lang, FOLLOW_UP_PROMPTS["fr"])
        prompt = f"{header}\n\nQuestion : {question}\nRéponse : {answer[:400]}"
        return self.llm.chat(prompt)

    # ------------------------------------------------------------------ #
    #  Utilitaires                                                         #
    # ------------------------------------------------------------------ #
    def detect_language(self, text: str) -> str:
        return self.parser._detect_language(text)

    def _get_stats(self) -> Dict:
        if not self._stats_cache:
            s = self.retriever.corpus_stats()
            self._stats_cache = {
                "total":    s.get("total",    0),
                "arabic":   s.get("arabic",   0),
                "year_min": s.get("year_min", "?"),
                "year_max": s.get("year_max", "?"),
            }
        return self._stats_cache

    # ------------------------------------------------------------------ #
    #  Construction du prompt enrichi                                      #
    # ------------------------------------------------------------------ #
    def _build_prompt(
        self,
        question: str,
        enriched: Dict,
        history: List[Dict],
        lang: str,
    ) -> str:
        stats  = self._get_stats()
        system = SYSTEM_PROMPTS.get(lang, SYSTEM_PROMPTS["fr"]).format(**stats)

        # ── Articles ────────────────────────────────────────────────────
        docs       = enriched.get("articles", [])
        doc_blocks = []
        for i, doc in enumerate(docs[:5], 1):
            authors  = ", ".join(doc.get("authors") or [])[:70] or "N/A"
            abstract = (doc.get("abstract") or "")[:250]
            doc_blocks.append(
                f"[{i}] {doc['title']} ({doc['publication_year']})\n"
                f"    Auteurs : {authors}\n"
                f"    Topic : {doc.get('primary_topic','?')} | "
                f"Région : {doc.get('region','?')} | "
                f"Citations : {doc.get('citations_count', 0)}\n"
                f"    {abstract}..."
            )
        context = "\n\n".join(doc_blocks) if doc_blocks else "(Aucun article correspondant)"

        # ── Entités (Agent 1) ────────────────────────────────────────────
        entities  = enriched.get("entities", [])
        ent_lines = []
        for ent in entities[:6]:
            label = (
                ent.get("normalized_text")
                or ent.get("entity_text")
                or ent.get("text", "?")
            )
            ent_lines.append(
                f"  • [{ent.get('entity_type','?')}] {label} "
                f"(conf: {ent.get('confidence', 0):.2f}) — "
                f"{str(ent.get('article_title','?'))[:60]}"
            )

        # ── Relations (Agent 1) ─────────────────────────────────────────
        relations = enriched.get("relations", [])
        rel_lines = []
        for rel in relations[:4]:
            rel_lines.append(
                f"  • {rel.get('subject_text','?')} "
                f"—[{rel.get('relation_type','?')}]→ "
                f"{rel.get('object_text','?')} "
                f"({rel.get('publication_year','?')})"
            )

        # ── Contexte statistique (Agent 2) ──────────────────────────────
        stats_ctx  = enriched.get("stats_ctx", {})
        stats_lines = []
        if stats_ctx.get("temporal_trends"):
            stats_lines.append("Tendances temporelles :")
            for row in stats_ctx["temporal_trends"][:5]:
                stats_lines.append(f"  {row}")
        if stats_ctx.get("comparative_analysis"):
            stats_lines.append("Comparaison arabe/international :")
            for row in stats_ctx["comparative_analysis"][:3]:
                stats_lines.append(f"  {row}")
        if stats_ctx.get("clusters"):
            stats_lines.append("Clusters thématiques :")
            for row in stats_ctx["clusters"][:3]:
                stats_lines.append(f"  {row}")
        if stats_ctx.get("statistical_tests"):
            for test in stats_ctx["statistical_tests"][:2]:
                stats_lines.append(f"Test : {test}")

        # ── Historique ──────────────────────────────────────────────────
        hist_lines = []
        for turn in history[-3:]:
            role = "Utilisateur" if turn["role"] == "user" else "Assistant"
            hist_lines.append(f"{role}: {turn['content'][:150]}")
        hist_text = "\n".join(hist_lines) if hist_lines else "(Début de conversation)"

        # ── Assemblage ──────────────────────────────────────────────────
        parts = [f"{system}\n", f"=== DOCUMENTS PERTINENTS ===\n{context}"]

        if ent_lines:
            parts.append(f"\n=== ENTITÉS IDENTIFIÉES (Agent 1) ===\n" + "\n".join(ent_lines))
        if rel_lines:
            parts.append(f"\n=== RELATIONS (Agent 1) ===\n" + "\n".join(rel_lines))
        if stats_lines:
            parts.append(f"\n=== DONNÉES STATISTIQUES (Agent 2) ===\n" + "\n".join(stats_lines))

        parts += [
            f"\n=== HISTORIQUE ===\n{hist_text}",
            f"\n=== QUESTION ===\n{question}",
            "\n=== RÉPONSE ===",
        ]
        return "\n".join(parts)

    # ------------------------------------------------------------------ #
    #  Chargement config YAML                                              #
    # ------------------------------------------------------------------ #
    def _load_config(self, path: str) -> Dict:
        candidates = [
            path,
            os.path.join(os.path.dirname(__file__), "..", "..", path),
            os.path.join(os.path.dirname(__file__), "..", "..", "config", "agent4.yaml"),
        ]
        for p in candidates:
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        return yaml.safe_load(f).get("chatbot", {})
                except Exception as e:
                    logger.warning(f"[Engine] Erreur config {p}: {e}")
        logger.warning("[Engine] agent4.yaml introuvable → valeurs par défaut")
        return {}

    def close(self):
        self.retriever.close()