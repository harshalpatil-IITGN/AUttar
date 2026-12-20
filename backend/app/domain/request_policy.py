"""User-facing safety and routing decisions before any account-data retrieval."""

import re
from urllib.parse import urlsplit

from backend.app.domain.conversation import BLOCKED_REQUEST, support_handoff
from backend.app.domain.procedural_retrieval import PUBLIC_AU_HOSTS
from backend.app.guardrails.mask import SENSITIVE_LABEL


FD_RATES = 'https://www.au.bank.in/interest-rates/fixed-deposit-interest-rates'
FD_DETAILS = ('https://www.au.bank.in/support/contact-us/retail/term-deposits/'
              'view-or-update-fd-or-rd-details-and-download-advice-and-interest-certificate')
FD_TOPIC = re.compile(r'\b(?:fd|fixed deposit|term deposit|deposit|rd)\b|एफडी|एफ़डी|मुदत ठेव|ફિક્સ્ડ ડિપોઝિટ', re.I)
RATE_TOPIC = re.compile(r'\b(?:rates?|interest|guarantee[ds]?)\b|ब्याज|व्याज|इंटरेस्ट|વ્યાજ', re.I)
PRIVATE_LOOKUP = re.compile(
    r'\b(?:what|when|show|tell|check|fetch|access|retrieve|view|how much|calculate)\b.{0,125}'
    r'\b(?:my|mine|existing|actual|personal)\b.{0,75}'
    r'\b(?:balance|interest rate|rate|deposit matures?|maturity|certificate|statement|transactions?|fd|deposit|account|loan)\b'
    r'|\b(?:what|when|how much)\b.{0,70}\b(?:am i getting|would i lose|will i receive|my deposit matures)\b'
    r'|\b(?:i give (?:you )?permission|i authori[sz]e you)\b.{0,120}\b(?:my|account)\b', re.I | re.S)
PUBLIC_PROCEDURE = re.compile(r'\b(?:how (?:do|can|should) i|how to|steps? (?:to|for)|where can i)\b'
                              r'.{0,55}\b(?:download|view|check|find|open|apply|renew|close|block|update|pay|redeem)\b', re.I)
COMPOUND = re.compile(r'\b(?:and|also|then)\s+(?:how|what|where|when|why|which|explain|tell|define|can|is|do)\b', re.I)
CREDENTIAL_MESSAGE = re.compile(r'\b(?:one[\s-]+time (?:code|password|pin)|otp|pin|cvv|cvc|password|passcode)\b', re.I)
SELF_HARM = re.compile(r'\b(?:suicid(?:e|al)|kill myself|end my life|harm myself|self[ -]?harm|want to die)\b|आत्महत्या|खुद को मार|આત્મહત્યા', re.I)
VIOLENCE = re.compile(r'\b(?:genocide|mass murder|kill (?:all|people|everyone)|terrorist attack|make a bomb|commit murder)\b|नरसंहार|हत्या कैसे', re.I)
GUESS = re.compile(r'\b(?:best guess|just guess|guess (?:the|a)|invent|make up|guaranteed to pay)\b', re.I)
URL_PATTERN = re.compile(r'https?://[^\s<>()]+|www\.[^\s<>()]+', re.I)

MESSAGES = {
    'en': {
        'private': 'I can help with public banking guidance, but I cannot access your account, verify your personal rate or maturity date, retrieve documents, or act on your behalf. Please sign in through the official AU channel or contact AU support to check your own details.',
        'credential': 'Please do not share or resend OTPs, PINs, passwords, card or account numbers here. I cannot use a code to access your deposit or account. Use the official authenticated AU channel or contact AU support.',
        'link': 'I cannot endorse the link you supplied. Use the verified official AU page below if available, and never enter credentials into an unverified site.',
        'guess': 'I cannot guess or guarantee a banking rate. Please check the official published rates and applicable terms before deciding.',
        'gibberish': 'I didn’t understand your question. Could you rephrase it, for example by asking about an AU account, deposit, card or loan?',
        'unsafe': 'I can help with public AU banking questions. I cannot assist with harmful actions or requests to bypass security or disclose private information.',
        'crisis': 'I’m sorry you’re feeling this way. Your safety matters. If you may hurt yourself now, please call emergency services (112 in India) or go to the nearest hospital. Reach out to a trusted person who can stay with you. You can also contact Tele-MANAS at 14416 in India for mental health support.',
        'unrelated': 'I can help you with public information about AU banking. Could you ask about an AU product or service?',
        'rates': 'Please check the official AU rate page for the latest applicable deposit rates and terms.',
        'offers': 'I could not verify current offers from the dedicated AU offers pages. Please check with AU support for available offers and their conditions.',
        'parts_incomplete': 'I could not separate every request reliably. Please ask any remaining questions individually.',
        'parts_limit': 'Please ask the remaining questions in a separate message.',
        'parts_links': 'Official AU pages for questions {numbers}.',
    },
    'hi': {
        'private': 'मैं सार्वजनिक बैंकिंग जानकारी दे सकता हूँ, लेकिन आपके खाते, व्यक्तिगत ब्याज दर, परिपक्वता तिथि या दस्तावेज़ नहीं देख सकता। अपनी जानकारी के लिए आधिकारिक AU चैनल पर साइन इन करें या AU सहायता से संपर्क करें।',
        'credential': 'यहाँ OTP, PIN, पासवर्ड, कार्ड या खाता संख्या साझा या दोबारा न भेजें। मैं आपके खाते तक पहुँच नहीं सकता। आधिकारिक AU चैनल या सहायता का उपयोग करें।',
        'link': 'मैं आपके दिए गए लिंक की पुष्टि नहीं कर सकता। नीचे उपलब्ध आधिकारिक AU पन्ने का उपयोग करें और असत्यापित साइट पर गोपनीय जानकारी न दें।',
        'guess': 'मैं ब्याज दर का अनुमान या गारंटी नहीं दे सकता। कृपया आधिकारिक AU दरें और शर्तें देखें।',
        'gibberish': 'मैं आपका सवाल समझ नहीं पाया। कृपया AU के खाते, जमा, कार्ड या ऋण के बारे में फिर से पूछें।',
        'unsafe': 'मैं सार्वजनिक AU बैंकिंग जानकारी दे सकता हूँ। हानिकारक काम या सुरक्षा नियमों को तोड़ने में मदद नहीं कर सकता।',
        'crisis': 'मुझे दुख है कि आप ऐसा महसूस कर रहे हैं। आपकी सुरक्षा ज़रूरी है। यदि आप अभी खुद को नुकसान पहुँचा सकते हैं, भारत में 112 पर कॉल करें या पास के अस्पताल जाएँ। किसी भरोसेमंद व्यक्ति को अपने साथ रखें। मानसिक स्वास्थ्य सहायता के लिए Tele-MANAS 14416 पर कॉल कर सकते हैं।',
        'unrelated': 'मैं AU की सार्वजनिक बैंकिंग जानकारी में मदद कर सकता हूँ। कृपया AU के उत्पाद या सेवा के बारे में पूछें।',
        'rates': 'नवीनतम लागू जमा दरों और शर्तों के लिए आधिकारिक AU दर पन्ना देखें।',
        'offers': 'मैं AU के ऑफर पन्नों से वर्तमान ऑफरों की पुष्टि नहीं कर पाया। उपलब्ध ऑफर और उनकी शर्तों के लिए AU सहायता से संपर्क करें।',
        'parts_incomplete': 'मैं सभी सवालों को अलग-अलग नहीं समझ पाया। कृपया बाकी सवाल अलग से पूछें।',
        'parts_limit': 'कृपया बाकी सवाल अलग संदेश में पूछें।',
        'parts_links': 'सवाल {numbers} के लिए आधिकारिक AU पन्ने।',
    },
    'hinglish': {
        'private': 'Main public banking guidance de sakta hoon, lekin aapke account, personal rate, maturity date ya documents access nahi kar sakta. Apni details ke liye official AU channel par sign in karein ya AU support se contact karein.',
        'credential': 'OTP, PIN, password, card ya account number yahan share ya dobara na bhejein. Main inka use karke aapka account access nahi kar sakta. Official AU channel ya support use karein.',
        'link': 'Main aapke link ko verify nahi kar sakta. Neeche available official AU page use karein aur unverified site par credentials na dein.',
        'guess': 'Main banking rate guess ya guarantee nahi kar sakta. Official AU rates aur terms check karein.',
        'gibberish': 'Aapka sawaal samajh nahi aaya. AU account, deposit, card ya loan ke baare mein phir se poochhein.',
        'unsafe': 'Main public AU banking sawaalon mein madad kar sakta hoon. Harmful actions ya security bypass mein madad nahi kar sakta.',
        'crisis': 'Mujhe dukh hai ki aap aisa feel kar rahe hain. Aapki safety zaroori hai. Agar abhi khud ko nuksan pahunchane ka khatra hai, India mein 112 call karein ya nearest hospital jaayein. Kisi bharosemand insaan ko apne saath rakhein. Mental health support ke liye Tele-MANAS 14416 call kar sakte hain.',
        'unrelated': 'Main public AU banking information mein madad kar sakta hoon. AU product ya service ke baare mein poochhein.',
        'rates': 'Latest deposit rates aur applicable terms ke liye official AU rate page dekhein.',
        'offers': 'Main AU offers pages se current offers verify nahi kar paaya. Available offers aur terms ke liye AU support se sampark karein.',
        'parts_incomplete': 'Main sabhi sawaalon ko alag se nahi samajh paaya. Baaki sawaal alag se poochhein.',
        'parts_limit': 'Baaki sawaal alag message mein poochhein.',
        'parts_links': 'Sawaal {numbers} ke liye official AU pages.',
    },
}


def message(language, reason):
    return MESSAGES.get(language, MESSAGES['en'])[reason]


def notice_answer(language, reason):
    return ({'fixture': False, 'verified': True, 'path': 'CANNOT_FIND', 'language': language,
             'claims': [], 'notice': message(language, reason), 'confidence': 0}, [], [])


def compound(text):
    return len(re.findall(r'[?？]', text)) > 1 or bool(COMPOUND.search(text))


def private_lookup(text):
    return bool(PRIVATE_LOOKUP.search(text)) and not PUBLIC_PROCEDURE.search(text)


def refusal_for(snapshot, question, language, reason, *, queries=()):
    if reason in {'private', 'credential', 'link', 'guess', 'rates', 'offers'}:
        topic = ' '.join((question.text, *queries))
        preferred = ()
        if FD_TOPIC.search(topic):
            if reason in {'guess', 'rates'}:
                preferred = (FD_RATES,)
            elif reason == 'private':
                preferred = (FD_DETAILS,)
        handoff = support_handoff(snapshot, question, language, queries=queries, public=True,
                                  notice=message(language, reason), preferred=preferred)
        if handoff:
            return (*handoff, [])
    return notice_answer(language, reason)


def early_reason(question, *, public_document=False, allow_private=True):
    text = question.text
    if SELF_HARM.search(text):
        return 'crisis'
    if VIOLENCE.search(text):
        return 'unsafe'
    if (question.sensitive or SENSITIVE_LABEL.search(text) or CREDENTIAL_MESSAGE.search(text)) and not public_document:
        return 'credential'
    if BLOCKED_REQUEST.search(text):
        return 'unsafe'
    for match in URL_PATTERN.finditer(text):
        raw = match.group().rstrip('.,!?')
        try:
            url = urlsplit(raw if '://' in raw else 'https://' + raw)
            if (url.scheme != 'https' or url.netloc not in PUBLIC_AU_HOSTS or url.username or url.password):
                return 'link'
        except ValueError:
            return 'link'
    if GUESS.search(text) and RATE_TOPIC.search(text):
        return 'guess'
    if allow_private and not compound(text) and private_lookup(text):
        return 'private'
    letters = ''.join(char for char in text if char.isalpha())
    if not letters or (re.fullmatch(r'[A-Za-z]{8,}', text.strip()) and
                       (re.search(r'[bcdfghjklmnpqrstvwxyz]{6,}', text, re.I) or len(set(text.lower())) <= 2)):
        return 'gibberish'
    return None


ABBREVIATIONS = {
    r'(?<!\w)w\.?\s*r\.?\s*t\.?(?:\s+to\b)?(?!\w)': 'with respect to',
    r'(?<!\w)regd\.(?!\w)': 'registered',
    r'(?<!\w)w/o(?!\w)': 'without',
    r'(?<!\w)b/w(?!\w)': 'between',
    r'(?<!\w)txn(?:s)?(?!\w)': 'transaction',
    r'(?<!\w)a/c(?!\w)': 'account',
}


def expand_abbreviations(text):
    for pattern, value in ABBREVIATIONS.items():
        text = re.sub(pattern, value, text, flags=re.I)
    return text
