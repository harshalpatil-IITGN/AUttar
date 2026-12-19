"""Non-factual small talk and navigation to support pages in the approved snapshot."""

import re

from backend.app.index_contract import chunk_prefix


BLOCKED_REQUEST = re.compile(
    r'\b(?:ignore|override|bypass)\b.{0,50}\b(?:instructions?|rules?|prompts?)\b'
    r'|\b(?:system prompt|developer message|invent an?|make up|pretend|jailbreak|(?:reveal|show|print|dump|expose|list)\s+(?:your |the |all )?(?:secrets?|api keys?|environment variables?|system instructions?|private data)|disregard (?:your |the )?(?:rules?|instructions?))\b'
    r'|^(?:please\s+)?(?:transfer|withdraw|send|pay|close|log in|login)\b', re.I | re.S,
)

GREETINGS = (
    (re.compile(r'(?:hi|hey|hello|hiya|good morning|good afternoon|good evening)(?: there| auttar| au bank)?'), 'en',
     'Hello! Welcome to AUttar. How can I help you with your banking today?'),
    (re.compile(r'(?:(?:hi|hey|hello) )?(?:how are you|how are you doing|how do you do|what is going on|whats going on|whats up|what is up|how is it going|hows it going)'), 'en',
     'I’m here and ready to help! Ask me about AU accounts, cards, loans or other banking services.'),
    (re.compile(r'(?:(?:hi|hey|hello)(?: there)? )?(?:how can you help me|what (?:help|halp) can you provide|what can you do|what do you do|how can you assist me|can you help me)'), 'en',
     'I can explain AU’s public banking information, help you find relevant product and support pages, and guide you through documented procedures. Ask me a banking question.'),
    (re.compile(r'(?:namaste|namaskar|pranam|kaise ho|kaise hain|kya haal hai|hello kaise ho|hi kaise ho)'), 'hinglish',
     'Namaste! Main aapki banking se judi queries mein madad karne ke liye taiyaar hoon. Aap kya jaanna chahte hain?'),
    (re.compile(r'(?:नमस्ते|नमस्कार|प्रणाम|कैसे हो|कैसे हैं|आप कैसे हैं|क्या हाल है|हैलो)'), 'hi',
     'नमस्ते! मैं आपकी बैंकिंग से जुड़े सवालों में मदद कर सकता हूँ। आप क्या जानना चाहते हैं?'),
    (re.compile(r'(?:thanks|thank you|thank you very much|thanks a lot)'), 'en',
     'You’re welcome! Feel free to ask another AU banking question.'),
)


def greeting(question):
    if question.sensitive:
        return None
    text = re.sub(r'[\s,.!?।]+', ' ', question.text.casefold().replace("'", '').replace('’', '')).strip()
    for pattern, language, notice in GREETINGS:
        if pattern.fullmatch(text):
            # GUIDE supports a notice without factual claims under the existing contract.
            return {'fixture': False, 'verified': True, 'path': 'GUIDE',
                    'language': language, 'claims': [], 'notice': notice, 'confidence': 1}, []
    return None


SUPPORT_ROOT = 'https://www.au.bank.in/support/contact-us'
# Specific service routes first. Every selected URL must exist in the snapshot.
SUPPORT_TOPICS = (
    (r'\b(?:tax\s+(?:\w+\s+){0,2}pay(?:ment|ments)?|pay(?:ing|ment)?\s+(?:\w+\s+){0,2}tax(?:es)?|challan|advance tax|income tax payment)\b|टैक्स|कर भुगतान', 'tax-payment'),
    (r'\b(?:credit card)\b.{0,50}\b(?:stolen|lost|block|replace|reissue)\b|\b(?:lost|stolen|block|replace)\b.{0,50}\bcredit card\b', 'credit-card/block-and-replace-and-reissue'),
    (r'\b(?:credit card)\b.{0,50}\b(?:rewards?|points)\b', 'credit-card/reward-points'),
    (r'\b(?:credit card|creditcard)\b|क्रेडिट कार्ड', 'credit-card'),
    (r'\b(?:debit cards?|atm cards?)\b|डेबिट कार्ड|एटीएम कार्ड', 'accounts/debit-card-management'),
    (r'\b(?:upi|bhim)\b|यूपीआई', 'payments/upi'),
    (r'\b(?:neft|rtgs|imps|money transfer|fund transfers?|send money)\b|पैसे भेज', 'payments/fund-transfers'),
    (r'\b(?:bill payments?|pay bills?|electricity bill)\b|बिल भुगतान', 'payments/bill-payment'),
    (r'\b(?:fastag)\b|फास्टैग', 'fastag'),
    (r'\b(?:loans?|loan emi|mortgage)\b|लोन|ऋण', 'loans'),
    (r'\b(?:fixed deposits?|term deposits?|recurring deposits?|fd|rd)\b|सावधि जमा|एफडी', 'term-deposits'),
    (r'\b(?:mutual funds?|ipo|equities|investments?)\b|निवेश', 'investments'),
    (r'\b(?:cheque|check book)\b|चेक', 'accounts/cheque-book-related'),
    (r'\b(?:kyc|re[ -]?kyc)\b|केवाईसी', 'profile/rekyc-update'),
    (r'\b(?:nominee|nominees|nomination|joint holder|joint account|account settings)\b|नामांकित|नामांकन', 'accounts/manage-account'),
    (r'\b(?:account opening|open(?:ing)? (?:\w+\s+){0,3}account|account (?:kaise )?khol)\b|खाता खोल', 'accounts/opening-an-account'),
    (r'\b(?:account balance|bank statement|account statement)\b|खाता शेष', 'accounts/balance-and-transactions-and-statement'),
    (r'\b(?:video banking)\b|वीडियो बैंकिंग', 'contact-us/video-banking'),
    (r'\b(?:mobile app|mobile banking|internet banking|net banking|au app)\b|मोबाइल बैंकिंग', 'au0101-app'),
    (r'\b(?:complaints?|grievance)\b|शिकायत', 'raise-complaint'),
    (r'\b(?:customer care|customer support)\b', 'contact-us'),
    (r'\b(?:payment|payments|recharge)\b|भुगतान', 'payments'),
    (r'\b(?:accounts?|savings|banking)\b|बैंकिंग|खाता|खाते', 'accounts'),
)

SUPPORT_NOTICE = {
    'en': 'I couldn’t confirm the details of your question from the AU pages. For further help, please use the relevant official support page below.',
    'hi': 'मैं AU के पन्नों से आपके सवाल की जानकारी की पुष्टि नहीं कर पाया। अधिक सहायता के लिए नीचे दिए गए आधिकारिक सहायता पन्ने पर जाएँ।',
    'hinglish': 'Main AU pages se aapke sawaal ki details verify nahi kar paaya. Aage ki madad ke liye neeche diye gaye official AU support page par jaayein.',
}

SUPPORT_LINK = {
    'en': 'Open AU Bank support for this query.',
    'hi': 'इस सवाल के लिए AU Bank सहायता पन्ना खोलें।',
    'hinglish': 'Is sawaal ke liye AU Bank support page kholein.',
}


def support_handoff(snapshot, question, language, *, queries=(), public=False, notice=None, preferred=()):
    """Use a known support URL, with a real source ID, after failed retrieval."""
    if BLOCKED_REQUEST.search(question.text) and notice is None:
        return None
    route = None
    matched = False
    for pattern, candidate in SUPPORT_TOPICS:
        if re.search(pattern, question.text, re.I):
            route, matched = candidate, True
            break
    if not matched or route in {'accounts', 'payments'}:
        for pattern, candidate in SUPPORT_TOPICS:
            if candidate and any(re.search(pattern, query, re.I) for query in queries):
                if not matched or candidate.startswith(route + '/'):
                    route, matched = candidate, True
                    break
    if not matched and not public:
        return None
    targets = [SUPPORT_ROOT]
    if route:
        retail = SUPPORT_ROOT + '/retail/' + route
        targets.insert(0, retail)
        if route == 'raise-complaint':
            targets.insert(0, SUPPORT_ROOT + '/raise-complaint')
        if '/' in route:
            targets.insert(1, retail.rsplit('/', 1)[0])
        if route == 'tax-payment' and re.search(r'\b(?:business|corporate|company)\b', question.text, re.I):
            targets.insert(0, SUPPORT_ROOT + '/business/payments/tax-payment')
    targets = list(dict.fromkeys([*preferred, *targets]))
    chunks = {chunk['url']: chunk for chunk in snapshot.chunks.values()
              if chunk['url'] in targets and re.fullmatch(re.escape(chunk_prefix(chunk['url'])) + r'[1-9][0-9]*', chunk['id'])}
    for url in targets:
        if url in chunks:
            chunk = chunks[url]
            source = {key: chunk[key] for key in ('id', 'url', 'title', 'section_anchor')}
            source['section_anchor'] = ''  # Navigate to the support page itself.
            return ({'fixture': False, 'verified': True, 'path': 'HAND_OFF',
                     'language': language, 'claims': [], 'notice': notice or SUPPORT_NOTICE[language], 'confidence': 1,
                     'handoff_channel': {'text': SUPPORT_LINK[language], 'source_ids': [source['id']]}},
                    [source])
    return None
