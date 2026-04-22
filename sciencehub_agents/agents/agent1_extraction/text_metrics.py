"""
ScienceHub ALECSO - Agent 1 : Métriques textuelles
Stockées dans articles.metadata['text_metrics']
"""

from __future__ import annotations
import re
from collections import Counter


def compute_text_metrics(text: str) -> dict:
    """
    Calcule les métriques de lisibilité et richesse lexicale.

    Retourne :
        flesch_reading_ease  : Score Flesch [0-100]
        avg_sentence_length  : Mots/phrase
        avg_word_length      : Chars/mot
        lexical_diversity    : TTR (unique/total) [0-1]
        vocab_richness       : Hapax ratio [0-1]
        word_count           : Nombre de mots
        sentence_count       : Nombre de phrases
        char_count           : Nombre de caractères
    """
    if not text or len(text.strip()) < 20:
        return {}

    sentences = _split_sentences(text)
    words     = _tokenize_words(text)

    if not words or not sentences:
        return {}

    wc = len(words)
    sc = len(sentences)
    syllables = sum(_syllables(w) for w in words)

    avg_sentence_len = wc / sc
    avg_word_len     = sum(len(w) for w in words) / wc

    # Flesch Reading Ease
    flesch = 206.835 - 1.015 * (wc / sc) - 84.6 * (syllables / wc)
    flesch = round(max(0.0, min(100.0, flesch)), 2)

    # Diversité lexicale (TTR)
    unique = set(w.lower() for w in words)
    ttr    = round(len(unique) / wc, 3)

    # Richesse vocabulaire (hapax legomena)
    freq   = Counter(w.lower() for w in words)
    hapax  = sum(1 for f in freq.values() if f == 1)
    vocab_richness = round(hapax / wc, 3)

    return {
        "flesch_reading_ease": flesch,
        "avg_sentence_length": round(avg_sentence_len, 2),
        "avg_word_length":     round(avg_word_len, 2),
        "lexical_diversity":   ttr,
        "vocab_richness":      vocab_richness,
        "word_count":          wc,
        "sentence_count":      sc,
        "char_count":          len(text),
    }


def _split_sentences(text: str) -> list[str]:
    return [s for s in re.split(r'(?<=[.!?])\s+', text.strip()) if len(s.strip()) > 5]


def _tokenize_words(text: str) -> list[str]:
    return re.findall(r'\b[a-zA-Z]{2,}\b', text)


def _syllables(word: str) -> int:
    word = word.lower()
    count = 0
    prev_vowel = False
    for ch in word:
        is_v = ch in "aeiouy"
        if is_v and not prev_vowel:
            count += 1
        prev_vowel = is_v
    if word.endswith("e") and count > 1:
        count -= 1
    return max(1, count)