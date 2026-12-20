"""Selective, local OCR for public AU informational images. No paid OCR calls."""

import csv
from collections import defaultdict
from dataclasses import replace
from difflib import SequenceMatcher
from hashlib import sha256
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urljoin, urlsplit, urlunsplit

from .fetcher import FetchError
from .scope import AU_IMAGE_HOST, UnsafeURL

RASTER = re.compile(r'\.(?:png|jpe?g|webp|bmp|tiff?)$', re.I)
DECORATION = re.compile(r'\b(?:logo|icon|favicon|avatar|ambassador|portrait|celebrity|card[ -]?(?:art|mockup)|decorative|spacer)\b', re.I)
INFORMATIONAL = re.compile(r'\b(?:infographic|poster|awareness|fraud|money[ -]?mule|safe[ -]?banking|stay[ -]?safe|security|alert|eligib\w*|fees?|charges?|rates?|offer|discount|cashback|terms|steps|checklist|instructions|notice|campaign|financial[ -]?literacy|kyc|digital arrest|apk scam)\b', re.I)
MAX_IMAGES_PER_PAGE = 12
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def is_image_url(url):
    parts = urlsplit(url)
    return bool(RASTER.search(parts.path) or (parts.hostname == AU_IMAGE_HOST
                and parts.path.startswith(('/is/image/aubank/', '/is/image/aubankstage/'))))


def candidate_url(tag, page, headings):
    source = tag.get('data-src') or tag.get('data-lazy-src') or tag.get('src') or ''
    if not source or source.startswith('data:'):
        return None
    url = urljoin(page, source)
    path = urlsplit(url).path
    if not is_image_url(url):
        return None
    label = ' '.join((tag.get('alt', ''), tag.get('title', ''), path.rsplit('/', 1)[-1], ' '.join(tag.get('class', []))))
    label = re.sub(r'[_-]', ' ', label)
    if DECORATION.search(label) or 'product image' in label.lower() or 'product card' in label.lower():
        return None
    for key in ('width', 'height'):
        value = str(tag.get(key, ''))
        if value.isdecimal() and int(value) < 120:
            return None
    parents = ' '.join(' '.join(p.get('class', [])) for p in list(tag.parents)[:4] if getattr(p, 'attrs', None))
    context = ' '.join(headings) + ' ' + parents.replace('-', ' ')
    if INFORMATIONAL.search(label + ' ' + context) or (urlsplit(page).hostname == 'offers.au.bank.in' and 'banner' in label.lower()):
        return url
    return None


def tesseract_command():
    configured = os.environ.get('AUTTAR_TESSERACT_CMD') or 'tesseract'
    return shutil.which(configured)


def ocr_languages():
    language = os.environ.get('AUTTAR_OCR_LANGUAGES', 'eng')
    if not re.fullmatch(r'[a-z]{3}(?:\+[a-z]{3})*', language):
        raise ValueError('invalid_ocr_languages')
    return language


def tessdata_path():
    from backend.app.domain.live_snapshot import DATA
    directory = Path(os.environ.get('AUTTAR_OCR_TESSDATA') or DATA / 'ocr')
    return directory if all((directory / (lang + '.traineddata')).is_file()
                            for lang in ocr_languages().split('+')) else None


def ocr_available():
    return bool(tesseract_command() or tessdata_path())


def agreed_lines(first, second):
    """Retain ordered text where independent resolutions agree on the letters.

    Ignore decorative OCR noise and numerical/URL lines. Whitespace-only OCR
    disagreements can be resolved using the reading with distinct words.
    """
    def clean_lines(text):
        chosen = []
        for line in text.splitlines():
            line = ' '.join(line.replace('\ufffd', '').split())
            if re.search(r'\d|https?://|www\.|[@₹%]', line) or len(line.split()) < 2:
                continue
            if sum(ch.isalpha() for ch in line) < 0.65 * len(line):
                continue
            chosen.append(line.strip(' |\\[]{}'))
        return chosen

    a, b = clean_lines(first), clean_lines(second)
    key = lambda line: ''.join(ch.casefold() for ch in line if ch.isalpha())
    def merge_spacing(left, right):
        # Both recognitions have the same letters. Keep word boundaries from
        # either reading so fused words such as 'Amoney' can be separated.
        boundaries = set()
        for line in (left, right):
            offset = 0
            for char in line:
                if char.isalpha():
                    offset += 1
                elif char.isspace() and offset:
                    boundaries.add(offset)
        letters = ''.join(char for char in left if char.isalpha())
        result = ''.join(char + (' ' if i in boundaries else '') for i, char in enumerate(letters, 1)).strip()
        punctuation = left.rstrip()[-1:]
        return result + (punctuation if punctuation in '.!?' and right.rstrip().endswith(punctuation) else '')
    matcher = SequenceMatcher(None, [key(line) for line in a], [key(line) for line in b], autojunk=False)
    paragraphs = []
    for match in matcher.get_matching_blocks():
        lines = [merge_spacing(a[match.a + i], b[match.b + i])
                 for i in range(match.size)]
        text = ' '.join(lines)
        if (len(text.split()) >= 8 and INFORMATIONAL.search(text) and text[0].isupper()
                and text.endswith(('.', '!', '?'))
                and not re.search(r'\b(?:ensures?|including|with|for|to|and|of|or|is|are|the)[.!?]$', text, re.I)):
            paragraphs.append(text)
    return '\n'.join(paragraphs)


def read_text(image, command=None):
    """Accept high-confidence words only and preserve the recognized line order."""
    import pymupdf

    if len(image) > MAX_IMAGE_BYTES:
        raise ValueError('image_too_large')
    pix = pymupdf.Pixmap(image)
    if pix.width * pix.height > 12_000_000 or min(pix.width, pix.height) < 120:
        return ''
    language = ocr_languages()
    if not command:
        # PyMuPDF already includes the OCR engine in the locked wheel. When
        # language data is installed locally, compare two image resolutions;
        # neither a confidence score nor a numeric banking fact is inferred.
        data = tessdata_path()
        if data is None:
            raise ValueError('ocr_unavailable')
        if pix.alpha:
            pix = pymupdf.Pixmap(pix, 0)
        if pix.colorspace.n != 3:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)

        def decode(bitmap):
            with pymupdf.open('pdf', bitmap.pdfocr_tobytes(language=language, tessdata=str(data))) as document:
                return document[0].get_text(sort=True).strip()

        def compare(bitmap, factor):
            first = decode(bitmap)
            second = decode(pymupdf.Pixmap(bitmap, int(bitmap.width * factor), int(bitmap.height * factor)))
            return agreed_lines(first, second)

        factor = 0.8 if pix.width * pix.height > 7_000_000 else 1.5
        full = compare(pix, factor)
        if not full and pix.width >= 400 and pix.height >= 240:
            # Text on posters often sits beside a photograph. Try overlapping
            # mid-page crops if full-image OCR loses agreement to artwork.
            for x0, y0, x1, y1 in ((.22, .28, .61, .70), (.15, .25, .65, .70), (.0, .25, .60, .75)):
                rect = pymupdf.IRect(int(x0 * pix.width), int(y0 * pix.height), int(x1 * pix.width), int(y1 * pix.height))
                crop = pymupdf.Pixmap(pix, pix.width, pix.height, rect)
                if full := compare(crop, 2):
                    break
        return full[:8000]
    result = subprocess.run([command, 'stdin', 'stdout', '-l', language, '--psm', '11', 'tsv'],
                            input=pix.tobytes('png'), capture_output=True, timeout=30, check=True)
    lines = defaultdict(list)
    for row in csv.DictReader(io.StringIO(result.stdout.decode('utf-8', errors='replace')), delimiter='\t'):
        word = (row.get('text') or '').strip()
        if word:
            key = tuple(row.get(k) for k in ('page_num', 'block_num', 'par_num', 'line_num'))
            lines[key].append((word, float(row['conf'])))
    accepted = [' '.join(word for word, _ in words) for words in lines.values()
                if min(conf for _, conf in words) >= 70 and sum(conf for _, conf in words) / len(words) >= 85]
    text = '\n'.join(line for line in accepted if not re.search(r'\d|https?://|www\.|[@₹%]', line))
    # A card logo or a short marketing caption is not useful knowledge.
    return text[:8000] if len(text.split()) >= 8 and INFORMATIONAL.search(text) else ''


class ImageOCR:
    def __init__(self, fetcher, *, recognize=None):
        self.fetcher = fetcher
        self.command = tesseract_command() if recognize is None else None
        if recognize is None and not self.command and not tessdata_path():
            raise ValueError('Install local OCR language data or configure AUTTAR_TESSERACT_CMD before enabling image OCR.')
        self.recognize = recognize or (lambda image: read_text(image, self.command))
        self.cache = {}
        self.stats = {'selected': 0, 'accepted': 0, 'skipped': 0, 'failed': 0}

    def scan_pdf_page(self, page):
        self.stats['selected'] += 1
        try:
            if page.rect.width * page.rect.height > 2_500_000:
                raise ValueError('page_too_large')
            text = self.recognize(page.get_pixmap(dpi=150, alpha=False).tobytes('png'))
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
            self.stats['failed'] += 1
            return ''
        self.stats['accepted' if text else 'skipped'] += 1
        return text

    def augment(self, document):
        from .extract import Block

        blocks = list(document.blocks)
        for candidate in document.images[:MAX_IMAGES_PER_PAGE]:
            self.stats['selected'] += 1
            try:
                url = self.fetcher.policy.clean(candidate.url)
                if urlsplit(url).hostname == AU_IMAGE_HOST:
                    parts = urlsplit(url)
                    # Request the same official image in a lossless format that
                    # the existing PyMuPDF wheel can decode.
                    url = self.fetcher.policy.clean(urlunsplit((parts.scheme, parts.netloc, parts.path, 'fmt=png', '')))
                fetched = self.fetcher.fetch(url, allowed_path=is_image_url)
                if fetched.response.code != 200 or not fetched.response.headers.get('content-type', '').lower().startswith('image/'):
                    self.stats['skipped'] += 1
                    continue
                digest = sha256(fetched.response.body).hexdigest()
                if digest not in self.cache:
                    self.cache[digest] = self.recognize(fetched.response.body)
                text = self.cache[digest]
            except UnsafeURL:
                self.stats['skipped'] += 1
                continue
            except FetchError as error:
                if error.status == 'blocked_by_site' and self.fetcher.blocked:
                    raise
                self.stats['failed'] += 1
                continue
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                self.stats['failed'] += 1
                continue
            if text and len(text.split()) >= 8 and INFORMATIONAL.search(text):
                blocks.append(Block((*candidate.heading, 'Image text (OCR)'), candidate.anchor, text))
                self.stats['accepted'] += 1
            else:
                self.stats['skipped'] += 1
        self.stats['skipped'] += max(0, len(document.images) - MAX_IMAGES_PER_PAGE)
        return replace(document, blocks=tuple(blocks))
