"""Téléchargement PDFs (arXiv + ACL)"""

import requests
import os
import time
from pathlib import Path
from database_postgresql import Database
import logging
from tqdm import tqdm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

PDF_DIR = Path("data/pdfs")
PDF_DIR.mkdir(parents=True, exist_ok=True)

def download_pdf(url, output_path, max_retries=3):
    """Télécharge un PDF avec retry"""
    
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
    
    for attempt in range(max_retries):
        try:
            response = requests.get(url, headers=headers, timeout=30, stream=True)
            response.raise_for_status()
            
            content_type = response.headers.get('Content-Type', '')
            if 'pdf' not in content_type.lower() and 'octet-stream' not in content_type.lower():
                return False, f"Not PDF ({content_type})"
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            file_size = os.path.getsize(output_path)
            if file_size < 10000:
                os.remove(output_path)
                return False, f"Too small ({file_size} bytes)"
            
            return True, "Success"
        
        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(2)
                continue
            return False, str(e)
    
    return False, "Max retries"

def construct_pdf_url(source, external_id, url, pdf_url):
    """Construit URL PDF (arXiv + ACL seulement)"""
    
    if pdf_url and pdf_url.strip():
        return pdf_url
    
    if source == 'arXiv':
        arxiv_id = external_id.replace('arXiv:', '').strip()
        return f"https://arxiv.org/pdf/{arxiv_id}.pdf"
    
    if source == 'ACL':
        if url:
            return url.rstrip('/') + '.pdf'
        elif external_id:
            return f"https://aclanthology.org/{external_id}.pdf"
    
    return None

def download_all_pdfs(limit=None, source_filter=None):
    """Télécharge PDFs (arXiv + ACL)"""
    
    db = Database()
    conn = db.get_connection()
    cursor = conn.cursor()
    
    query = '''
        SELECT id, source, external_id, url, pdf_url
        FROM articles
        WHERE pdf_downloaded = FALSE
        AND source IN ('arXiv', 'ACL')
    '''
    
    if source_filter:
        query += f" AND source = '{source_filter}'"
    
    if limit:
        query += f" LIMIT {limit}"
    
    cursor.execute(query)
    articles = cursor.fetchall()
    
    logger.info(f"📥 Téléchargement de {len(articles)} PDFs...")
    
    success = 0
    fail = 0
    
    for article in tqdm(articles, desc="PDFs"):
        aid, source, ext_id, url, pdf_url = article
        
        try:
            pdf_download_url = construct_pdf_url(source, ext_id, url, pdf_url)
            
            if not pdf_download_url:
                continue
            
            safe_id = ext_id.replace('/', '_').replace(':', '_')[:50]
            output_path = PDF_DIR / f"{source}_{safe_id}.pdf"
            
            if output_path.exists():
                cursor.execute('''
                    UPDATE articles SET pdf_downloaded = TRUE, pdf_local_path = %s WHERE id = %s
                ''', (str(output_path), aid))
                success += 1
                continue
            
            ok, msg = download_pdf(pdf_download_url, output_path)
            
            if ok:
                cursor.execute('''
                    UPDATE articles SET pdf_downloaded = TRUE, pdf_local_path = %s WHERE id = %s
                ''', (str(output_path), aid))
                success += 1
            else:
                fail += 1
            
            if (success + fail) % 50 == 0:
                conn.commit()
            
            time.sleep(1)
        
        except Exception as e:
            fail += 1
            continue
    
    conn.commit()
    conn.close()
    
    logger.info(f"\n✅ Succès: {success}, Échecs: {fail}")
    logger.info(f"   Taux: {success/(success+fail)*100:.1f}%")

# ================================================================== #
#  Point d'entrée programmable (pour collect_monthly.py)             #
# ================================================================== #
def main(limit: int = None, source_filter: str = None):
    """
    Point d'entrée pour appel depuis un autre script.
    
    Args:
        limit: Nombre max de PDFs à télécharger (None = tous)
        source_filter: Filtrer par source ('arXiv' ou 'ACL', None = les deux)
    """
    download_all_pdfs(limit=limit, source_filter=source_filter)


# ================================================================== #
#  Point d'entrée CLI                         #
# ================================================================== #
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='Téléchargement PDFs')
    parser.add_argument('--limit', type=int, help='Max PDFs')
    parser.add_argument('--source', type=str, help='arXiv ou ACL')
    
    args = parser.parse_args()
    
    # ✅ Appel de la fonction main() avec les args CLI
    main(limit=args.limit, source_filter=args.source)