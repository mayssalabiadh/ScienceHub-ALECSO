"""
chatbot_ui.py — Composant ChatBot RAG avec traductions unifiées (FR/EN/AR)
ScienceHub ALECSO — Agent 4
"""
import json
import uuid
import hashlib
from pathlib import Path

import streamlit as st
from loguru import logger

# ── Imports traduction UNIFIÉS avec le dashboard ─────────────────────
from agents.agent3_synthesis.translator import T, apply_rtl


MAX_HISTORY = 5
SESSIONS_DIR = Path("logs/chat_sessions")
SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


# ================================================================== #
#  CSS — Styles unifiés + Input fixé en bas + Support RTL             #
# ================================================================== #
_CSS_FIXED_INPUT = """
<style>
/* ── Style unifié pour les cartes de l'en-tête ───────────────────── */
.header-card {
    background-color: var(--secondary-background-color, #f0f2f6);
    border: 1px solid var(--border-color, #e0e0e0);
    border-radius: 0.5rem;
    padding: 0.6rem 1rem;
    text-align: center;
    margin-bottom: 0.5rem;
    box-shadow: 0 1px 2px rgba(0,0,0,0.05);
    transition: all 0.2s ease;
}
.header-card:hover {
    box-shadow: 0 2px 4px rgba(0,0,0,0.08);
}
.header-card-title {
    font-size: 0.75rem;
    color: var(--text-color-secondary, #666);
    margin-bottom: 0.2rem;
    font-weight: 500;
}
.header-card-value {
    font-size: 1.1rem;
    font-weight: 700;
    color: var(--text-color, #333);
}

/* ── Input fixé en bas ──────────────────────────────────────────── */
.stChatInputContainer {
    position: fixed !important;
    bottom: 0 !important;
    left: 0 !important;
    right: 0 !important;
    z-index: 9999 !important;
    background-color: var(--background-color, white) !important;
    padding: 0.75rem 1rem !important;
    border-top: 1px solid var(--border-color, rgba(0,0,0,0.1)) !important;
    max-width: 900px;
    margin: 0 auto;
}

/* Padding bas pour éviter le chevauchement */
.main .block-container {
    padding-bottom: 120px !important;
}

/* Animation fluide pour les messages */
.stChatMessage {
    animation: fadeIn 0.2s ease-in;
}
@keyframes fadeIn {
    from { opacity: 0; transform: translateY(5px); }
    to { opacity: 1; transform: translateY(0); }
}

/* ── Support RTL pour l'arabe ───────────────────────────────────── */
[dir="rtl"] .header-card { text-align: right; }
[dir="rtl"] .stChatMessage { direction: rtl; text-align: right; }
[dir="rtl"] .stExpander { direction: rtl; }
</style>
"""


# ================================================================== #
#  Persistance fichier JSON                                            #
# ================================================================== #
def _session_file(sid: str) -> Path:
    safe = hashlib.md5(sid.encode()).hexdigest()
    return SESSIONS_DIR / f"session_{safe}.json"


def _load_session(sid: str) -> dict:
    path = _session_file(sid)
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"[ChatUI] Lecture session {sid} échouée: {e}")
    return {"messages": [], "sources_map": {}}


def _save_session(sid: str, messages: list, sources_map: dict):
    path = _session_file(sid)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(
                {"messages": messages, "sources_map": sources_map},
                f, ensure_ascii=False, indent=2, default=str,
            )
    except Exception as e:
        logger.warning(f"[ChatUI] Sauvegarde session {sid} échouée: {e}")


def _deserialize_sources_map(raw: dict) -> dict:
    """Clés JSON (str) → reconvertit les numériques en int."""
    result = {}
    for k, v in raw.items():
        if isinstance(k, str) and k.lstrip("-").isdigit():
            result[int(k)] = v
        else:
            result[k] = v
    return result


# ================================================================== #
#  Initialisation session                                              #
# ================================================================== #
def _init_chat_session():
    """Initialise ou restaure la session chatbot."""
    # Gestion ID via URL
    params = st.query_params
    if "sid" in params:
        sid = params["sid"]
    else:
        sid = str(uuid.uuid4())[:12].upper()
        st.query_params["sid"] = sid

    # Première visite : charger historique
    if "chat_session_id" not in st.session_state:
        st.session_state.chat_session_id = sid
        saved = _load_session(sid)
        st.session_state.chat_messages = saved.get("messages", [])
        st.session_state.chat_sources_map = _deserialize_sources_map(saved.get("sources_map", {}))
    
    # Engine lazy loading
    if "chat_engine" not in st.session_state:
        from agents.agent4_chatbot.chatbot_engine import ChatbotEngine
        st.session_state.chat_engine = ChatbotEngine()


# ================================================================== #
#  Helper : affichage avec support RTL                                 #
# ================================================================== #
def _render_text(text: str, lang: str, **kwargs):
    """Affiche un texte avec direction RTL si arabe (sans apply_rtl pour éviter inversion)."""
    if lang == "ar":
        # Pour l'arabe, on utilise juste dir="rtl" sans apply_rtl qui inverse mal
        st.markdown(f'<div dir="rtl" style="text-align: right;">{text}</div>', unsafe_allow_html=True, **kwargs)
    else:
        st.markdown(text, **kwargs)


# ================================================================== #
#  Affichage sources                                                   #
# ================================================================== #
def _render_sources(docs: list, lang: str):
    """Affiche les articles sources dans un expander (avec traductions unifiées)."""
    if not docs:
        return
    
    # Titre de l'expander traduit via T()
    sources_label = T("chat_sources", lang)
    expander_title = f"{sources_label} ({len(docs)} articles)"
    
    with st.expander(expander_title, expanded=False):
        for j, doc in enumerate(docs, 1):
            authors = ", ".join(doc.get("authors") or [])[:80] or "N/A"
            score = doc.get("score") or 0
            
            # Traduction du badge arabophone via T()
            arabic_label = T("chat_arabic", lang)
            arabic_badge = f" 🌍 {arabic_label}" if doc.get("is_arabic_focused") else ""
            
            # Formatage avec support RTL si nécessaire
            title_text = f"[{j}] {doc['title']} ({doc['publication_year']})"
            authors_text = f"👤 {authors}"
            meta_text = f"🏷️ {doc.get('primary_topic','?')} · 📍 {doc.get('region','?')} · ⭐ `{score:.3f}`{arabic_badge}"
            
            if lang == "ar":
                title_text = apply_rtl(title_text, lang)
                authors_text = apply_rtl(authors_text, lang)
                meta_text = apply_rtl(meta_text, lang)
            
            st.markdown(f"**{title_text}**\n\n{authors_text}  \n{meta_text}")
            
            if doc.get("url"):
                link_text = T("chat_view_article", lang)
                if lang == "ar":
                    link_text = apply_rtl(link_text, lang)
                st.markdown(f"🔗 [{link_text}]({doc['url']})")
            
            if j < len(docs):
                st.divider()


# ================================================================== #
#  Composant principal                                               #
# ================================================================== #
def render_chatbot():
    """Composant ChatBot — version finale avec traductions unifiées via T()."""
    
    # 0. Récupérer la langue depuis le dashboard (clé "lang_sel")
    lang_opt = st.session_state.get("lang_sel", "🇫🇷 FR")
    lang_map = {"🇫🇷 FR": "fr", "🇬🇧 EN": "en", "🇸🇦 AR": "ar"}
    lang = lang_map.get(lang_opt, "fr")
    
    # 1. CSS en premier (avec support RTL)
    st.markdown(_CSS_FIXED_INPUT, unsafe_allow_html=True)
    
    # 2. Initialisation session
    _init_chat_session()

    engine = st.session_state.chat_engine
    sid = st.session_state.chat_session_id
    n_conv = len(st.session_state.chat_messages) // 2

    # ── En-tête : Titre + Contrôles (avec traductions via T()) ──────
    col_title, col_controls = st.columns([3, 2])
    
    with col_title:
        # Titre principal traduit via T()
        chat_title = T("chat_title", lang)
        if lang == "ar":
            # Pour l'arabe, on met juste le texte sans emoji au début
            st.markdown(f'## {chat_title} 🤖')
        else:
            st.markdown(f"## 🤖 {chat_title}")
        
        # Sous-titre traduit via T()
        chat_subtitle = T("chat_subtitle", lang)
        _render_text(chat_subtitle, lang)
    
    with col_controls:
        # Carte 1 : Compteur de conversations (texte traduit via T())
        conversations_label = T("chat_conversations", lang)
        st.markdown(
            f"""
            <div class="header-card">
                <div class="header-card-title">💬 {conversations_label}</div>
                <div class="header-card-value">{n_conv} / {MAX_HISTORY}</div>
            </div>
            """,
            unsafe_allow_html=True
        )
        
        # Barre de progression
        st.progress(n_conv / MAX_HISTORY)
        
        # Carte 2 : Bouton Effacer (texte traduit via T())
        clear_label = T("chat_clear", lang)
        if st.button(f"🗑️ {clear_label}", use_container_width=True, key="btn_clear_header"):
            st.session_state.chat_messages = []
            st.session_state.chat_sources_map = {}
            _save_session(sid, [], {})
            st.rerun()
        
        # Statut Ollama (texte traduit via T())
        if not engine.llm.is_available():
            offline_msg = T("chat_ollama_offline", lang)
            st.caption(f"⚠️ {offline_msg}")

    st.divider()

    # ── Historique messages ──────────────────────────────────────────
    for i, msg in enumerate(st.session_state.chat_messages):
        avatar = "👤" if msg["role"] == "user" else "🤖"
        with st.chat_message(msg["role"], avatar=avatar):
            # Affichage du message avec support RTL si arabe
            if lang == "ar":
                st.markdown(f'<div dir="rtl" style="text-align: right;">{msg["content"]}</div>', unsafe_allow_html=True)
            else:
                st.markdown(msg["content"])
            
            # Sources pour les messages assistant
            if msg["role"] == "assistant":
                sources = st.session_state.chat_sources_map.get(i, [])
                _render_sources(sources, lang)

    # ── Limite atteinte ──────────────────────────────────────────────
    if n_conv >= MAX_HISTORY:
        limit_msg = T("chat_limit_reached", lang, max_history=MAX_HISTORY)
        clear_label = T("chat_clear", lang)
        st.warning(
            f"⚠️ {limit_msg}. {T('chat_clear', lang)}",
            icon="⚠️",
        )

    # ── Zone de saisie ──────────────────────────────────────────────
    ollama_ok = engine.llm.is_available()
    
    # Placeholder traduit via T()
    placeholder = T("chat_placeholder", lang)
    
    # Désactivation si limite ou Ollama hors ligne
    disabled = (n_conv >= MAX_HISTORY or not ollama_ok)
    
    question = st.chat_input(placeholder, disabled=disabled)

    if not question:
        return  # Sortie propre si pas de nouvelle question

    # ── Traitement de la question ────────────────────────────────────

    # 1. Afficher message utilisateur
    with st.chat_message("user", avatar="👤"):
        # Utilisateur : pas de RTL forcé (laisser le navigateur gérer)
        st.markdown(question)
    st.session_state.chat_messages.append({"role": "user", "content": question})

    # 2. Récupération sources
    history = st.session_state.chat_messages[:-1]
    enriched = engine.get_sources_enriched(question, history)
    docs = enriched.get("articles", [])

    # 3. Réponse streaming
    with st.chat_message("assistant", avatar="🤖"):
        response_placeholder = st.empty()
        full_response = ""
        for chunk in engine.answer_stream(question, history):
            full_response += chunk
            # Affichage progressif
            if lang == "ar":
                response_placeholder.markdown(f'<div dir="rtl" style="text-align: right;">{full_response}▌</div>', unsafe_allow_html=True)
            else:
                response_placeholder.markdown(full_response + "▌")
        
        # Version finale
        if lang == "ar":
            response_placeholder.markdown(f'<div dir="rtl" style="text-align: right;">{full_response}</div>', unsafe_allow_html=True)
        else:
            response_placeholder.markdown(full_response)
        
        # Sources avec traductions unifiées
        _render_sources(docs, lang)

    # 4. Sauvegarde
    idx = len(st.session_state.chat_messages)
    st.session_state.chat_messages.append({"role": "assistant", "content": full_response})
    st.session_state.chat_sources_map[idx] = docs
    _save_session(sid, st.session_state.chat_messages, st.session_state.chat_sources_map)
