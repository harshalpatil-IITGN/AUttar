"""Extract heading-aware HTML and page-aware PDF blocks."""

from dataclasses import dataclass
from datetime import date
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, NavigableString, Tag

WORDS = re.compile(r"[\w\u0900-\u097f]+(?:[.,][0-9]+)?", re.UNICODE)
DATE_HINT = re.compile(r"\beffective(?: date| from| as of)?\s*[:—-]?\s*(\d{4}-\d{2}-\d{2})", re.I)
NOINDEX = re.compile(r"\b(?:noindex|none)\b", re.I)
LAYOUT = re.compile(r"cookie[-_ ]?(?:banner|consent|notice)|footer|breadcrumb|navigation", re.I)


@dataclass(frozen=True)
class Block:
    heading: tuple[str, ...]
    anchor: str
    text: str
    table: bool = False


@dataclass(frozen=True)
class ImageCandidate:
    url: str
    heading: tuple[str, ...]
    anchor: str


@dataclass(frozen=True)
class Document:
    title: str
    blocks: tuple[Block, ...]
    canonical: str | None = None
    noindex: bool = False
    links: tuple[str, ...] = ()
    images: tuple[ImageCandidate, ...] = ()


def tidy(value: str) -> str:
    return " ".join(value.split())


def table_text(rows) -> str:
    return "\n".join(
        "| " + " | ".join(tidy(cell or "").replace("|", r"\|") for cell in row) + " |"
        for row in rows if row
    )


def extract_html(body: bytes, url: str) -> Document:
    soup = BeautifulSoup(body, "html.parser")
    title = tidy(soup.title.get_text(" ", strip=True)) if soup.title else ""
    link = soup.find("link", rel="canonical", href=True)
    canonical = urljoin(url, link["href"]) if link else None
    noindex = any(
        NOINDEX.search(tag.get("content", ""))
        for tag in soup.find_all("meta")
        if tag.get("name", "").casefold() in {"robots", "auttarbot"}
    )
    links = tuple(dict.fromkeys(a["href"] for a in soup.select("a[href]")))
    for tag in soup.select("script, style, nav, footer, aside, noscript, template, [role=navigation]"):
        if getattr(tag, "parent", None) is not None:
            tag.decompose()
    for tag in soup.find_all(True):
        if tag.attrs and LAYOUT.search(" ".join([tag.get("id", ""), *tag.get("class", [])])):
            tag.decompose()
    main = soup.select_one("main, [role=main], article") or soup.body or soup
    h1 = main.find("h1")
    title = title or (tidy(h1.get_text(" ", strip=True)) if h1 else "") or "Untitled page"
    blocks = []
    images = []
    heading = []
    anchor = ""

    def visit(node):
        nonlocal anchor
        if isinstance(node, Tag):
            if node.name == 'img':
                from .image_ocr import candidate_url
                if candidate := candidate_url(node, url, [label for _, label in heading]):
                    images.append(ImageCandidate(candidate, tuple(label for _, label in heading), anchor))
                return
            if node.name in {"h1", "h2", "h3", "h4", "h5", "h6", "summary"}:
                text = tidy(node.get_text(" ", strip=True))
                level = 7 if node.name == "summary" else int(node.name[1])
                while heading and heading[-1][0] >= level:
                    heading.pop()
                if text:
                    heading.append((level, text))
                container_id = node.parent.get("id", "") if isinstance(node.parent, Tag) else ""
                # A missing DOM ID refers to the page itself.
                anchor = node.get("id", "") or container_id
                return
            if node.name == "table":
                rows = [[cell.get_text(" ", strip=True) for cell in row.find_all(["th", "td"], recursive=False)]
                        for row in node.find_all("tr")]
                text = table_text(rows)
                if caption := node.find("caption", recursive=False):
                    text = "\n".join((tidy(caption.get_text(" ", strip=True)), text))
                if text:
                    blocks.append(Block(tuple(label for _, label in heading), anchor, text, True))
                return
            if node.name in {"p", "dt", "dd", "blockquote"} and not node.find("table"):
                text = tidy(node.get_text(" ", strip=True))
                if text:
                    blocks.append(Block(tuple(label for _, label in heading), anchor, text))
                for image in node.find_all('img'):
                    visit(image)
                return
            for child in node.children:
                visit(child)
        elif isinstance(node, NavigableString) and type(node) is NavigableString:
            text = tidy(str(node))
            if text:
                blocks.append(Block(tuple(label for _, label in heading), anchor, text))

    visit(main)
    return Document(title, tuple(blocks), canonical, noindex, links, tuple(dict.fromkeys(images)))


def extract_pdf(body: bytes, image_ocr=None) -> Document:
    import pymupdf

    blocks = []
    with pymupdf.open(stream=body, filetype="pdf") as pdf:
        title = tidy((pdf.metadata or {}).get("title") or "") or "PDF document"
        for number, page in enumerate(pdf, 1):
            if image_ocr is not None and len(page.get_text().split()) < 8:
                if number <= 40:
                    if text := image_ocr.scan_pdf_page(page):
                        blocks.append(Block((f'Page {number}', 'Image text (OCR)'), f'page={number}', text))
                else:
                    image_ocr.stats['skipped'] += 1
                continue
            tables = page.find_tables().tables
            positioned = [(table.bbox[1], table_text(table.extract()), True) for table in tables]
            lines = {}
            for x0, y0, x1, y1, word, block_id, line_id, _ in page.get_text("words", sort=True):
                middle = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
                if any(pymupdf.Rect(table.bbox).contains(middle) for table in tables):
                    continue
                line_y, words = lines.setdefault((block_id, line_id), (y0, []))
                words.append(word)
            positioned.extend((y, " ".join(words), False) for y, words in lines.values())
            for _, content, is_table in sorted(positioned, key=lambda item: item[0]):
                if content:
                    blocks.append(Block((f"Page {number}",), f"page={number}", content, is_table))
    return Document(title, tuple(blocks))


def language(text: str) -> str:
    letters = [char for char in text if char.isalpha()]
    hindi = sum("\u0900" <= char <= "\u097f" for char in letters)
    if hindi and hindi / len(letters) >= 0.2:
        return "hi"
    tokens = set(WORDS.findall(text.casefold()))
    if len(tokens & {"hai", "hain", "kya", "bachat", "jama", "kitna", "kaise", "liye"}) >= 2:
        return "hinglish"
    return "en"


def effective_date(text: str) -> str | None:
    if match := DATE_HINT.search(text):
        try:
            return date.fromisoformat(match[1]).isoformat()
        except ValueError:
            pass
    return None
