"""
Configuration Collectors — ScienceHub ALECSO
Gère les paramètres par source : OpenAlex, arXiv, ERIC, Semantic Scholar, ACL, Zenodo
"""

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# OPENALEX
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

import os


OPENALEX_CONFIG = {
    'base_url': 'https://api.openalex.org/works',
    'email':    'alecso@sciencehub.org',
    "api_key": os.getenv("OPENALEX_API_KEY", ""),
    'per_page': 200,
    'timeout':  30,

    'concepts': {
        'C154945302': 'Artificial Intelligence',
        'C119857082': 'Machine Learning',
        'C41008148':  'Computer Science',
        'C86803240':  'Biology',
        'C71924100':  'Medicine',
        'C41895202':  'Education',
        'C134018914': 'Higher Education',
        'C134560507': 'Educational Technology',
        'C138885662': 'Philosophy',
        'C162324750': 'History',
        'C15744967':  'Linguistics',
        'C127413603': 'Literature',
        'C205649164': 'Anthropology',
        'C204321447': 'Natural Language Processing',
        'C11661580':  'Speech Recognition',
        'C70721514':  'Machine Translation',
    },

    'arabic_queries': [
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
        'arabic education technology',
        'e-learning arab world',
        'higher education arab countries',
        'arabic language teaching',
        'education policy arab',
        'stem education middle east',
        'arabic cultural heritage',
        'arab digital humanities',
        'arabic literature digital',
        'islamic heritage preservation',
        'arabic manuscripts digitization',
        'arab world knowledge',
    ],

    'max_per_arabic_query': 200,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ARXIV
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ARXIV_CONFIG = {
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

    'arabic_queries': [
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
        'abs:"middle east" AND abs:"machine learning"',
        'abs:"arab world" AND abs:nlp',
        'abs:"mena" AND abs:"artificial intelligence"',
        'abs:QCRI AND abs:arabic',
        'abs:MBZUAI',
        'abs:"Qatar Computing Research"',
    ],

    'max_per_arabic_query': 200,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ERIC
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ERIC_CONFIG = {
    'base_url': 'https://api.ies.ed.gov/eric/',
    'timeout': 30,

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

    'arabic_keywords': [
        'arab world education',
        'arabic language education',
        'middle east education',
        'north africa education',
        'Islamic education',
        'Saudi Arabia education',
        'Egypt education',
        'Tunisia education',
        'Morocco education',
        'Jordan education',
        'Lebanon education',
        'UAE education',
        'Qatar education',
        'Algeria education',
        'arabic language teaching',
        'Arabic as second language',
        'arabic literacy',
        'bilingual education arabic',
        'arabic curriculum',
        'arabic school',
        'madrasa',
        'e-learning arabic',
        'online learning arab',
        'educational technology arab',
        'mooc arabic',
        'gulf university',
        'arab university',
        'higher education arab countries',
        'university reform arab',
        'academic freedom arab',
        'refugee education middle east',
        'education conflict arab',
    ],

    'max_per_keyword': 200,
    'max_per_arabic_keyword': 200,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# SEMANTIC SCHOLAR
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

SEMANTIC_SCHOLAR_CONFIG = {
    'base_url': 'https://api.semanticscholar.org/graph/v1',
    'api_key': os.getenv("SEMANTIC_SCHOLAR_API_KEY", ""),
    'timeout': 30,
    'delay_seconds': 3,

    'queries': [
        'machine learning',
        'artificial intelligence',
        'deep learning',
        'natural language processing',
        'computer vision',
    ],

    'arabic_queries': [
        'arabic natural language processing',
        'arabic sentiment analysis',
        'arabic machine translation',
        'arabert',
        'QCRI arabic',
        'MBZUAI',
    ],

    'max_per_query': 200,
    'max_per_arabic_query': 200,
}

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ACL ANTHOLOGY
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ACL_CONFIG = {
    'timeout': 30,

    'main_conferences': [
        'acl', 'emnlp', 'naacl', 'eacl', 'coling', 'conll', 'lrec'
    ],

    'workshops': [
        'wanlp', 'arabicnlp', 'osact',
        'wmt', 'semeval', 'bea', 'sigmorphon',
        'lchange', 'wildre', 'lt4all', 'constraint',
    ],

    'years_to_collect': list(range(2016, 2026)),
    'max_per_conference': 200,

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
# ZENODO
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

ZENODO_CONFIG = {
    'base_url': 'https://zenodo.org/api/records',
    'timeout': 30,
    'delay_seconds': 2,

    'queries': [
        'digital humanities',
        'cultural heritage',
        'open access research',
        'scientific data',
    ],

    'arabic_queries': [
        'arabic cultural heritage',
        'islamic heritage',
        'arabic manuscripts',
        'arab digital humanities',
        'arabic digitization',
        'arabic archives',
        'arabic library',
        'arabic language corpus',
        'arabic dataset nlp',
        'arabic text corpus',
        'arabic speech dataset',
        'middle east research data',
        'north africa dataset',
        'arab world open data',
        'arabic literature corpus',
        'islamic studies data',
        'arab history digital',
        'arabic music dataset',
        'arabic calligraphy',
    ],

    'max_per_query': 200,
    'max_per_arabic_query': 200,
}