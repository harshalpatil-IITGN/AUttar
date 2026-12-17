"""Small deterministic language hint for the supported chat languages.

Use only masked input. Ambiguous short text keeps the UI language preference.
This is a heuristic, not a calibrated multilingual classifier.
"""
import re

STRONG_HINGLISH = {'kaise', 'kaisa', 'kaisi', 'kaunsa', 'kaunsi', 'konsa', 'konsi',
                   'kya', 'kyun', 'kyu', 'chahiye', 'batao', 'bataye', 'kholen',
                   'khole', 'khulwana', 'nahi', 'nahin'}
HINDI_WORDS = {'hai', 'hain', 'ho', 'ka', 'ki', 'ke', 'mein', 'mai', 'mera', 'meri',
               'mere', 'mujhe', 'saath', 'milta', 'milti', 'karna', 'kare', 'hota',
               'hoti', 'bachche', 'bacha', 'sawaal'}


def detect_language(masked_text, fallback='en'):
    if re.search(r'[\u0904-\u0939\u0958-\u0961]', masked_text):
        return 'hi'
    words = set(re.findall(r'[a-z]+', masked_text.casefold()))
    if words & STRONG_HINGLISH or len(words & HINDI_WORDS) >= 2:
        return 'hinglish'
    return fallback if fallback in {'en', 'hi', 'hinglish'} else 'en'
