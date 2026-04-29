"""
ScienceHub ALECSO - Connexion PostgreSQL
Pool de connexions partagé par tous les agents.
UTF-8 robuste avec fallback latin-1
"""

import os
from contextlib import contextmanager
from typing import Generator

import psycopg2
import psycopg2.extras
import psycopg2.extensions
from psycopg2.pool import ThreadedConnectionPool
from dotenv import load_dotenv
from loguru import logger

load_dotenv()

_pool: ThreadedConnectionPool | None = None


# ─── Décodeur UTF-8 avec fallback latin-1 ─────────────────────────────
def _utf8_fallback_decoder(value, cursor):
    """Décode les bytes en UTF-8, avec fallback latin-1 si échec."""
    if value is None:
        return None
    if isinstance(value, str):
        return value  # Déjà décodé
    if isinstance(value, bytes):
        try:
            return value.decode('utf-8')
        except UnicodeDecodeError:
            logger.warning(f"Fallback latin-1 pour bytes: {value[:50]!r}")
            return value.decode('latin-1', errors='replace')
    return value


def _register_utf8_fallback(conn):
    """Enregistre le décodeur personnalisé sur la connexion."""
    # TEXT type OID = 25, VARCHAR = 1043
    for oid in [25, 1043, 1015, 1009]:  # text, varchar, text[], varchar[]
        new_type = psycopg2.extensions.new_type(
            (oid,), f'UTF8_FALLBACK_{oid}', _utf8_fallback_decoder
        )
        psycopg2.extensions.register_type(new_type, conn)
        psycopg2.extensions.register_type(new_type)  # Global aussi


# ─── Pool de connexions ───────────────────────────────────────────────
def get_pool() -> ThreadedConnectionPool:
    global _pool
    if _pool is None:
        conn_params = {
            "minconn": 2,
            "maxconn": 10,
            "host": os.getenv("POSTGRES_HOST"),
            "port": int(os.getenv("POSTGRES_PORT")),
            "dbname": os.getenv("POSTGRES_DB"),
            "user": os.getenv("POSTGRES_USER"),
            "password": os.getenv("POSTGRES_PASSWORD"),
            "client_encoding": "UTF8",
            "options": "-c client_encoding=UTF8",
            "async": False,
        }
        
        _pool = ThreadedConnectionPool(**conn_params)
        logger.info("Pool PostgreSQL initialisé avec UTF-8")

        # Initialiser les connexions existantes avec le fallback decoder
        conns = [_pool.getconn() for _ in range(_pool.minconn)]
        for conn in conns:
            conn.set_client_encoding('UTF8')
            _register_utf8_fallback(conn)  # ← CRITIQUE : fallback decoder
            _pool.putconn(conn)

    return _pool


@contextmanager
def get_connection() -> Generator:
    pool = get_pool()
    conn = pool.getconn()
    try:
        _register_utf8_fallback(conn)
        yield conn
        conn.commit()
    except Exception as e:
        conn.rollback()
        logger.error(f"Erreur DB, rollback : {e}")
        raise
    finally:
        pool.putconn(conn)


@contextmanager
def get_cursor(cursor_factory=psycopg2.extras.RealDictCursor) -> Generator:
    with get_connection() as conn:
        cursor = conn.cursor(cursor_factory=cursor_factory)
        try:
            #Forcer UTF-8 au niveau de la session SQL aussi
            cursor.execute("SET CLIENT_ENCODING TO 'UTF8';")
            yield cursor
        finally:
            cursor.close()


def test_connection() -> bool:
    try:
        with get_cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM articles;")
            result = cur.fetchone()
            logger.info(f"Connexion OK — {result['total']} articles en base")
            
            # Test de décodage sur un champ texte potentiellement problématique
            cur.execute("SELECT title FROM articles LIMIT 1;")
            test_row = cur.fetchone()
            if test_row:
                logger.info(f"Test décodage OK: title = {test_row['title'][:50]!r}")
            return True
    except UnicodeDecodeError as e:
        logger.error(f"❌ Erreur d'encodage PostgreSQL : {e}")
        logger.error("💡 Vérifie que ta base est en UTF-8 : SELECT pg_encoding_to_char(encoding) FROM pg_database WHERE datname = current_database();")
        return False
    except Exception as e:
        logger.error(f"Connexion PostgreSQL échouée : {e}")
        return False