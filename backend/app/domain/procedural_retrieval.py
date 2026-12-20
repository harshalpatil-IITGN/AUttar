"""Find dedicated AU procedure pages by their title and URL in the pinned corpus."""

import re
from urllib.parse import urlsplit

from backend.app.domain.retrieval import tokens
from backend.app.index_contract import chunk_prefix
from backend.app.ingestion.scope import PUBLIC_AU_HOSTS


ACTIONS = {
    'cancel': 'close', 'cancelled': 'close', 'cancellation': 'close',
    'cancelation': 'close', 'cancallation': 'close', 'canceling': 'close', 'cancelling': 'close',
    'closing': 'close', 'closure': 'close',
    'opening': 'open', 'blocking': 'block', 'activation': 'activate',
    'replacement': 'replace', 'changing': 'update', 'change': 'update',
    'updating': 'update', 'payment': 'pay', 'payments': 'pay', 'paying': 'pay',
    'redemption': 'redeem', 'renewal': 'renew', 'downloading': 'download',
    'checking': 'check', 'linking': 'link', 'transferring': 'transfer',
}
PROCEDURE_ACTIONS = frozenset(ACTIONS.values()) | {
    'open', 'block', 'activate', 'replace', 'update', 'pay', 'redeem', 'renew',
    'download', 'check', 'link', 'transfer', 'add', 'report', 'freeze', 'get',
}
FILLER = frozenset('''a an the how what which where when can could would should do does did i me my
    you your we our to for from of in on at by with and or is are be it this that there please
    help direct guide guides guidance through step steps process procedure instructions way
    explain tell give show want need know about details detail go going ahead proceed
    au bank small finance banking quickly securely easily'''.split())
PLURALS = {'cards': 'card', 'accounts': 'account', 'deposits': 'deposit', 'loans': 'loan',
           'statements': 'statement', 'bills': 'bill', 'child': 'kids', 'children': 'kids',
           'saving': 'savings'}
SCOPE_QUALIFIERS = frozenset('corporate business salaried employed nri senior student kids minor joint premium maturity premature'.split())


def topic_words(text, *, normalize_action=True):
    words = set(tokens(text)) - FILLER
    if normalize_action:
        words = {ACTIONS.get(word, word) for word in words}
        if (words & PROCEDURE_ACTIONS) - {'get'}:
            words.discard('get')
    return {PLURALS.get(word, word) for word in words}


def is_procedure(words):
    return len(words & PROCEDURE_ACTIONS) == 1 and bool(words - PROCEDURE_ACTIONS)


def named_variant_allowed(chunk, question, queries):
    """Keep a named card/account/deposit's conditions scoped to that variant."""
    raw_words = topic_words(question)
    query_words = raw_words | set().union(*(topic_words(query) for query in queries))
    if not (query_words & PROCEDURE_ACTIONS):
        return True
    path = urlsplit(chunk['url']).path.rstrip('/').split('/')
    categories = {
        'credit-cards': {'credit', 'card'}, 'debit-cards': {'debit', 'card'},
        'savings-account': {'savings', 'account'}, 'current-account': {'current', 'account'},
        'fixed-deposit': {'fixed', 'deposit'},
    }
    for category, subject in categories.items():
        if category not in path[:-1] or not subject <= query_words:
            continue
        if category not in {'credit-cards', 'debit-cards'} and not query_words & {'close', 'update', 'renew', 'block'}:
            continue
        leaf = topic_words(path[-1])
        if subject <= leaf:
            # Match the actual product name in the user/resolved question;
            # a model rewrite alone cannot select an unrequested variant.
            qualifiers = leaf - subject
            if qualifiers and not (qualifiers & PROCEDURE_ACTIONS):
                return qualifiers <= raw_words
    return True


def dedicated_page(snapshot, question, queries, language):
    """Recall one precise how-to page even when dense search misses its chunks.

    For English require the user's own topic terms. For translated requests use
    the English search plan, which must retain any named product. Multi-action
    requests continue through the ordinary multi-page evidence path.
    """
    # A translated compound question must fit the same page across all its
    # planned searches before the dedicated-page shortcut is eligible.
    texts = [question] if language == 'en' else [' '.join(queries)]
    topics = [(topic_words(text), topic_words(text, normalize_action=False)) for text in texts]
    topics = [(words, literal) for words, literal in topics if is_procedure(words)
              and ('card' not in words or words & {'credit', 'debit'})]
    if not topics:
        return []

    pages = {}
    for chunk in snapshot.chunks.values():
        url = urlsplit(chunk['url'])
        if (not re.search(r'/(?:blogs?|support|faq)(?:/|$)', url.path)
                or url.scheme != 'https' or url.netloc not in PUBLIC_AU_HOSTS
                or not re.fullmatch(re.escape(chunk_prefix(chunk['url'])) + r'[1-9][0-9]*', chunk['id'])):
            continue
        pages.setdefault(chunk['url'], []).append(chunk)

    candidates = []
    for url, chunks in pages.items():
        title = chunks[0]['title'].split('|', 1)[0]
        path = urlsplit(url).path
        metadata = title + ' ' + path.rstrip('/').rsplit('/', 1)[-1]
        words = topic_words(metadata)
        literal = topic_words(metadata, normalize_action=False)
        for requested, original in topics:
            if not requested <= words:
                continue
            # Prefer a page devoted to the same action and subject, then a
            # support/FAQ page when the topic match is otherwise equal.
            extra = words - requested
            if extra & (PROCEDURE_ACTIONS | SCOPE_QUALIFIERS):
                continue
            candidates.append((len(extra), -len(original & literal), '/blogs/' in path, url))
    if not candidates:
        return []

    selected = pages[min(candidates)[-1]]
    # Heading-based chunks are ordered by the original document. This keeps
    # successive steps together, including sections with no query keywords.
    return sorted(selected, key=lambda chunk: int(chunk['id'].rsplit('#', 1)[1]))


def guide_handoff(chunk, language):
    """A navigation result based on a matched title, without procedural claims."""
    source = {key: chunk[key] for key in ('id', 'url', 'title', 'section_anchor')}
    source['section_anchor'] = ''
    notices = {
        'en': 'I found an AU guide for this process. Please refer to the page below for the instructions I could not verify here.',
        'hi': 'इस प्रक्रिया के लिए AU का मार्गदर्शन पृष्ठ मिला है। जिन निर्देशों की मैं यहाँ पुष्टि नहीं कर पाया, उनके लिए नीचे दिया गया पृष्ठ देखें।',
        'hinglish': 'Is process ke liye AU ka guide mila hai. Jo instructions main yahan verify nahi kar paaya, unke liye neeche diya gaya page dekhein.',
    }
    links = {'en': 'Open the AU guide.', 'hi': 'AU का मार्गदर्शन पृष्ठ खोलें।',
             'hinglish': 'AU ka guide kholein.'}
    return ({'fixture': False, 'verified': True, 'path': 'HAND_OFF',
             'language': language, 'claims': [], 'notice': notices[language], 'confidence': 1,
             'handoff_channel': {'text': links[language], 'source_ids': [source['id']]}}, [source])
