"""Presentation-only basic-word filter. Never changes coverage or phrase matching."""
import json
from pathlib import Path

# The private build uses a textbook-based list; the public repository ships a small demo list.
_DATA_DIR = Path(__file__).resolve().parents[1] / 'data'
_DATA_FILE = _DATA_DIR / 'basic_words_new_horizon_2025.json'
if not _DATA_FILE.exists():
    _DATA_FILE = _DATA_DIR / 'basic_words_demo.json'
_DATA = json.loads(_DATA_FILE.read_text())
BASIC_WORDS = frozenset(_DATA['words'])
_SUPPLEMENT = _DATA.get('supplement', {})
BASIC_WORDS = BASIC_WORDS | frozenset(_SUPPLEMENT.get('official_additional_words', [])) | frozenset(_SUPPLEMENT.get('editorial_basic_words', []))
SOURCE_NAME = _DATA['name'] + '＋補足基本語'
SOURCE_URL = _DATA['source_url']

def filter_unknown_words(result, enabled):
    if not enabled:
        return result
    excluded = {word: count for word, count in result['unknown_word_frequency'].items()
                if word.lower() in BASIC_WORDS}
    result['unknown_word_frequency'] = {word: count for word, count in result['unknown_word_frequency'].items()
                                        if word not in excluded}
    result['unknown_words'] = sorted(result['unknown_word_frequency'])
    result['word_sources'] = {word: sources for word, sources in result['word_sources'].items()
                              if word not in excluded}
    result['basic_word_filter'] = {'source_name': SOURCE_NAME, 'source_url': SOURCE_URL,
                                   'excluded_word_frequency': excluded}
    return result
