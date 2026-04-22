"""
Configuration centrale du système ScienceHub ALECSO
"""

from pathlib import Path
from datetime import datetime, timedelta

# Chemins du projet
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
LOGS_DIR = BASE_DIR / "logs"
DB_PATH = DATA_DIR / "sciencehub_alecso.db"

# Créer les dossiers nécessaires
DATA_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)

# Configuration de collecte
DEFAULT_START_DATE = "2016-01-01"
DEFAULT_LOOKBACK_DAYS = 7

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# OPENALEX CONFIG ENRICHIE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

OPENALEX_CONFIG = {
    'base_url': 'https://api.openalex.org/works',
    'email': 'alecso@sciencehub.org',
    'per_page': 200,
    'timeout': 30,

    # Concepts généraux (existants)
    'concepts': {
        # Sciences
        'C154945302': 'Artificial Intelligence',
        'C119857082': 'Machine Learning',
        'C41008148': 'Computer Science',
        'C86803240': 'Biology',
        'C71924100': 'Medicine',
        # Éducation
        'C41895202': 'Education',
        'C134018914': 'Higher Education',
        'C134560507': 'Educational Technology',
        # Culture
        'C138885662': 'Philosophy',
        'C162324750': 'History',
        'C15744967': 'Linguistics',
        'C127413603': 'Literature',
        'C205649164': 'Anthropology',
        # NLP (nouveau)
        'C204321447': 'Natural Language Processing',
        'C11661580':  'Speech Recognition',
        'C70721514':  'Machine Translation',
    },

    # Requêtes textuelles ciblées monde arabe
    # Utilisées en PLUS des concepts pour cibler le corpus arabe
    'arabic_queries': [
        # NLP & IA arabes
        'arabic natural language processing',
        'arabic nlp',
        'arabic machine translation',
        'arabic sentiment analysis',
        'arabic speech recognition',
        'arabic text classification',
        'arabic named entity recognition',
        'arabic information extraction',
        'arabic question answering',
        'arabic language model',
        'arabic bert',
        'arabert',
        'arabic dialect',
        'dialectal arabic',
        'levantine arabic',
        'egyptian arabic',
        'maghrebi arabic',
        'gulf arabic',
        # Éducation monde arabe
        'arabic education technology',
        'e-learning arab world',
        'higher education arab countries',
        'arabic language teaching',
        'education policy arab',
        'stem education middle east',
        # Culture & patrimoine arabe
        'arabic cultural heritage',
        'arab digital humanities',
        'arabic literature digital',
        'islamic heritage preservation',
        'arabic manuscripts digitization',
        'arab world knowledge',
    ],

    # Filtrage par institutions arabes
    # Pour filtrer les résultats OpenAlex par institution
    'arabic_institutions': [
        'I201448701',  # Qatar University
        'I114027177',  # KAUST
        'I79101948',   # King Saud University
        'I1286593975', # MBZUAI
        'I136229675',  # QCRI
        'I162150246',  # American University of Beirut
        'I205783295',  # Cairo University
        'I114457229',  # University of Tunis
        'I184919668',  # Mohammed V University Morocco
        'I162150246',  # University of Jordan
    ],

    # Nombre max d'articles par query arabe
    'max_per_arabic_query': 200,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ARXIV CONFIG ENRICHIE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ARXIV_CONFIG = {
    # Catégories générales (existantes)
    'categories': {
        'cs.AI': 'Artificial Intelligence',
        'cs.CL': 'Computation and Language',
        'cs.LG': 'Machine Learning',
        'cs.CV': 'Computer Vision',
        'cs.CY': 'Computers and Society',
        'cs.HC': 'Human-Computer Interaction',
        'cs.DL': 'Digital Libraries',
    },
    'max_per_category': 200,
    'delay_seconds': 3,

    # Requêtes ciblées monde arabe
    # Recherche dans titre ET abstract
    'arabic_queries': [
        # NLP & IA
        'abs:"arabic nlp"',
        'abs:"arabic language processing"',
        'ti:arabic AND abs:nlp',
        'abs:"arabic sentiment"',
        'abs:"arabic translation"',
        'abs:"arabic speech"',
        'abs:"arabic dialect"',
        'abs:"dialectal arabic"',
        'abs:arabert',
        'abs:"arabic bert"',
        'abs:"arabic language model"',
        'abs:"arabic text"',
        'abs:"arabic question answering"',
        'abs:"arabic named entity"',
        'abs:"arabic morphology"',
        'abs:"arabic machine translation"',
        # Recherche MENA/Middle East
        'abs:"middle east" AND abs:"machine learning"',
        'abs:"arab world" AND abs:nlp',
        'abs:"mena" AND abs:"artificial intelligence"',
        # Institutions arabes
        'abs:QCRI AND abs:arabic',
        'abs:MBZUAI',
        'abs:"Qatar Computing Research"',
    ],

    # Nombre max par query arabe
    'max_per_arabic_query': 150,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ERIC CONFIG ENRICHIE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ERIC_CONFIG = {
    'base_url': 'https://api.ies.ed.gov/eric/',
    'timeout': 30,

    # Mots-clés généraux (existants)
    'keywords': [
        'education policy',
        'educational innovation',
        'e-learning',
        'distance education',
        'educational technology',
        'pedagogy',
        'STEM education',
        'higher education',
        'digital literacy',
    ],

    # Mots-clés ciblés monde arabe
    'arabic_keywords': [
        # Éducation monde arabe générale
        'arab world education',
        'arabic language education',
        'middle east education',
        'north africa education',
        'Islamic education',
        # Pays spécifiques
        'Saudi Arabia education',
        'Egypt education',
        'Tunisia education',
        'Morocco education',
        'Jordan education',
        'Lebanon education',
        'UAE education',
        'Qatar education',
        'Algeria education',
        # Thématiques éducatives arabes
        'arabic language teaching',
        'Arabic as second language',
        'arabic literacy',
        'bilingual education arabic',
        'arabic curriculum',
        'arabic school',
        'madrasa',
        # Technologies éducatives arabes
        'e-learning arabic',
        'online learning arab',
        'educational technology arab',
        'mooc arabic',
        # Enseignement supérieur arabe
        'gulf university',
        'arab university',
        'higher education arab countries',
        'university reform arab',
        'academic freedom arab',
        # Recherche arabe en éducation
        'refugee education middle east',
        'education conflict arab',
    ],

    'max_per_keyword': 200,
    'max_per_arabic_keyword': 150,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SEMANTIC SCHOLAR CONFIG ENRICHIE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SEMANTIC_SCHOLAR_CONFIG = {
    'base_url': 'https://api.semanticscholar.org/graph/v1',
    'timeout': 30,
    'delay_seconds': 3,

    # Requêtes générales (existantes)
    'queries': [
        'machine learning',
        'artificial intelligence',
        'deep learning',
        'natural language processing',
        'computer vision',
    ],

    # Requêtes ciblées monde arabe
    'arabic_queries': [
        'arabic natural language processing',
        'arabic language model',
        'arabic nlp',
        'arabic sentiment analysis',
        'arabic machine translation',
        'arabert',
        'arabic dialect identification',
        'arabic speech recognition',
        'arabic text classification',
        'arabic information retrieval',
        'arabic question answering',
        'arabic named entity recognition',
        'arabic morphological analysis',
        'arabic word embeddings',
        'arabic deep learning',
        'middle east artificial intelligence',
        'QCRI arabic',
        'MBZUAI',
    ],

    'max_per_query': 100,
    'max_per_arabic_query': 100,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ACL CONFIG ENRICHIE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ACL_CONFIG = {
    'timeout': 30,

    # Conférences générales (existantes)
    'main_conferences': [
        'acl', 'emnlp', 'naacl', 'eacl', 'coling', 'conll', 'lrec'
    ],

    # *Workshops incluant NLP arabe
    'workshops': [
        # Workshops arabe (PRIORITAIRES)
        'wanlp',        # Workshop Arabic NLP (toutes années)
        'arabicnlp',    # Arabic NLP Workshop (nouveau nom)
        'osact',        # Offensive Speech Arabic
        # Workshops multilingues (contiennent articles arabes)
        'wmt',          # Machine Translation (inclut arabe)
        'semeval',      # Semantic Evaluation (inclut arabe)
        'bea',          # Building Educational Applications
        'sigmorphon',   # Morphologie (inclut arabe)
        'lchange',      # Language Change
        'wildre',       # Workshop on Indian and Related Languages
        'lt4all',       # Language Technology for All (inclut arabe)
        'constraint',   # Combating Online Hostile Posts
    ],

    # Années étendues (existant : 2021-2025)
    'years_to_collect': list(range(2016, 2026)),

    'max_per_conference': 200,

    # Volumes WANLP explicites (garantie de collecte)
    'wanlp_volumes': {
        2016: '2016.wanlp-1',
        2017: '2017.wanlp-1',
        2018: '2018.wanlp-1',
        2019: '2019.wanlp-1',
        2020: '2020.wanlp-1',
        2021: '2021.wanlp-1',
        2022: '2022.wanlp-1',
        2023: '2023.arabicnlp-1',
        2024: '2024.arabicnlp-1',
    },
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ZENODO CONFIG ENRICHIE
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ZENODO_CONFIG = {
    'base_url': 'https://zenodo.org/api/records',
    'timeout': 30,
    'delay_seconds': 2,

    # Queries générales culture (existantes)
    'queries': [
        'digital humanities',
        'cultural heritage',
        'open access research',
        'scientific data',
    ],

    # Queries ciblées monde arabe
    'arabic_queries': [
        # Patrimoine culturel arabe
        'arabic cultural heritage',
        'islamic heritage',
        'arabic manuscripts',
        'arab digital humanities',
        'arabic digitization',
        'arabic archives',
        'arabic library',
        # Linguistique & langue
        'arabic language corpus',
        'arabic dataset nlp',
        'arabic text corpus',
        'arabic speech dataset',
        # Recherche MENA
        'middle east research data',
        'north africa dataset',
        'arab world open data',
        # Culture & histoire
        'arabic literature corpus',
        'islamic studies data',
        'arab history digital',
        'arabic music dataset',
        'arabic calligraphy',
    ],

    'max_per_query': 200,
    'max_per_arabic_query': 150,
}

# Configuration PostgreSQL
POSTGRES_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'sciencehub_alecso',
    'user': 'postgres',  
    'password': 'postgresql', 
}

# Configuration logging
LOGGING_CONFIG = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'standard': {
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        },
    },
    'handlers': {
        'file': {
            'class': 'logging.FileHandler',
            'filename': str(LOGS_DIR / f'sciencehub_{datetime.now().strftime("%Y%m%d")}.log'),
            'formatter': 'standard',
            'encoding': 'utf-8'
        },
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'standard',
        },
    },
    'root': {
        'level': 'INFO',
        'handlers': ['file', 'console']
    }
}

