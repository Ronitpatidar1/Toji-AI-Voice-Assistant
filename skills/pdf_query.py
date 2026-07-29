import os
import sys
from pathlib import Path
from typing import List, Dict, Optional, Tuple
import PyPDF2
import re
from collections import defaultdict

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config.settings import USER_NAME

PDF_COMMAND_PATTERNS = [
    r"(?:search|find|query)\s+(?:for|in|about|on|the)?\s*(?:a\s+)?pdfs?\s*(?:for|about|on)?\s*(?P<query>.+)",
    r"(?:search|find|query|look)\s+(?P<query>.+?)\s+(?:in|from)\s+(?:a\s+)?pdfs?",
    r"pdfs?\s*(?:for|about|on)?\s*(?P<query>.+)",
]

COMMON_PDF_TERMS = re.compile(r"\b(?:query|search|find|pdf|pdfs|in|for|about|on|the|a|an|document)\b", re.IGNORECASE)

def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\n", " ").strip())


def _extract_pdf_query(command: str) -> str:
    cmd = command.strip()
    for pattern in PDF_COMMAND_PATTERNS:
        match = re.search(pattern, cmd, flags=re.IGNORECASE)
        if match and match.group('query'):
            return _normalize_text(match.group('query'))
    cleaned = COMMON_PDF_TERMS.sub(' ', cmd)
    return _normalize_text(cleaned)

class PDFQuery:
    """PDF querying and information extraction system."""

    def __init__(self):
        self.pdf_cache = {}  # Cache for loaded PDFs
        self._overlay_data = None

    def find_pdfs(self, directory: str = None) -> List[Path]:
        """Find all PDF files in a directory."""
        if directory is None:
            # Search common locations
            search_paths = [
                Path.home() / "Desktop",
                Path.home() / "Documents",
                Path.home() / "Downloads",
                Path("C:/Users/Public/Documents"),
            ]
        else:
            search_paths = [Path(directory)]

        pdf_files = []
        for path in search_paths:
            if path.exists():
                pdf_files.extend(path.rglob("*.pdf"))

        return pdf_files

    def load_pdf(self, pdf_path: Path) -> Optional[PyPDF2.PdfReader]:
        """Load a PDF document with caching."""
        if pdf_path in self.pdf_cache:
            return self.pdf_cache[pdf_path]

        try:
            reader = PyPDF2.PdfReader(str(pdf_path))
            self.pdf_cache[pdf_path] = reader
            return reader
        except Exception as e:
            print(f"Error loading PDF {pdf_path}: {e}")
            return None

    def extract_text_from_pdf(self, pdf_path: Path) -> str:
        """Extract all text from a PDF."""
        reader = self.load_pdf(pdf_path)
        if not reader:
            return ""

        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"

        return text

    def search_pdf(self, pdf_path: Path, query: str, case_sensitive: bool = False) -> List[Dict]:
        """Search for text in a PDF and return matching pages/lines."""
        reader = self.load_pdf(pdf_path)
        if not reader:
            return []

        results = []
        flags = 0 if case_sensitive else re.IGNORECASE
        query = query.strip()
        if not query:
            return results

        def _extract_matches(page_text: str, pattern: str):
            found = []
            for match in re.finditer(pattern, page_text, flags):
                start = max(0, match.start() - 120)
                end = min(len(page_text), match.end() + 120)
                context = page_text[start:end]
                context = re.sub(r"\s+", " ", context).strip()
                found.append({
                    'page': page_num + 1,
                    'match': match.group(),
                    'context': context,
                    'position': match.start()
                })
            return found

        for page_num in range(len(reader.pages)):
            try:
                page = reader.pages[page_num]
                page_text = _normalize_text(page.extract_text() or "")
            except Exception:
                continue

            exact_pattern = re.escape(query)
            page_matches = _extract_matches(page_text, exact_pattern)
            if not page_matches and len(query.split()) > 1:
                tokens = [t for t in re.split(r"\s+", query) if len(t) >= 4]
                for token in tokens:
                    page_matches.extend(_extract_matches(page_text, re.escape(token)))

            results.extend(page_matches)

        return results

    def get_pdf_summary(self, pdf_path: Path) -> Dict:
        """Get basic information about a PDF."""
        reader = self.load_pdf(pdf_path)
        if not reader:
            return {}

        info = {
            'filename': pdf_path.name,
            'path': str(pdf_path),
            'pages': len(reader.pages),
            'title': 'Unknown',
            'author': 'Unknown',
            'subject': 'Unknown',
            'creator': 'Unknown',
        }

        metadata = getattr(reader, 'metadata', None) or getattr(reader, 'documentInfo', None)
        if metadata:
            def _field(key, default='Unknown'):
                try:
                    value = getattr(metadata, key, None)
                    if not value and isinstance(metadata, dict):
                        value = metadata.get(f'/{key.capitalize()}', None)
                    return _normalize_text(str(value)) if value else default
                except Exception:
                    return default

            info['title'] = _field('title', info['title'])
            info['author'] = _field('author', info['author'])
            info['subject'] = _field('subject', info['subject'])
            info['creator'] = _field('creator', info['creator'])

        return info

    def summarize_pdf(self, pdf_path: Path, max_sentences: int = 4) -> Dict:
        text = self.extract_text_from_pdf(pdf_path)
        if not text:
            return {
                'summary': f"Unable to extract text from '{pdf_path.name}'.",
                'lines': ["No readable content found."]
            }

        text = _normalize_text(text)
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip()) > 20]
        if not sentences:
            sentences = [text[:280]]

        summary = ' '.join(sentences[:max_sentences])
        if len(summary) > 360:
            summary = summary[:357].rsplit(' ', 1)[0] + '...'

        lines = []
        for sentence in sentences[:5]:
            lines.append(sentence if len(sentence) <= 80 else sentence[:77].rsplit(' ', 1)[0] + '...')

        return {
            'summary': summary,
            'lines': lines
        }

    def set_overlay_data(self, title: str, path: str, lines: List[str]):
        self._overlay_data = {
            'title': title,
            'path': path,
            'lines': lines,
        }

    def clear_overlay_data(self):
        self._overlay_data = None

    def get_overlay_data(self) -> Optional[Dict]:
        return self._overlay_data

    def find_relevant_pdfs(self, query: str, max_results: int = 5) -> List[Tuple[Path, int]]:
        """Find PDFs that contain the query terms."""
        pdf_files = self.find_pdfs()
        relevant_pdfs = []

        for pdf_path in pdf_files:
            try:
                results = self.search_pdf(pdf_path, query)
                if results:
                    relevant_pdfs.append((pdf_path, len(results)))
            except Exception:
                continue

        # Sort by number of matches
        relevant_pdfs.sort(key=lambda x: x[1], reverse=True)
        return relevant_pdfs[:max_results]

# Global PDF query instance
pdf_query = PDFQuery()

def query_pdf(command: str) -> str:
    """Query PDFs for information."""
    query = _extract_pdf_query(command)
    if not query:
        return "Please specify what to search for in PDFs."

    relevant_pdfs = pdf_query.find_relevant_pdfs(query)
    if not relevant_pdfs:
        return f"No PDFs found containing '{query}'. Try specifying more exact search terms or a directory."

    best_pdf, match_count = relevant_pdfs[0]
    results = pdf_query.search_pdf(best_pdf, query)
    if not results:
        return f"I found {match_count} possible matches in '{best_pdf.name}', but I could not extract usable text for '{query}'."

    info = pdf_query.get_pdf_summary(best_pdf)
    top_results = results[:4]

    response_lines = [
        f"I accessed '{best_pdf.name}'.",
        f"This document has {info['pages']} pages.",
        f"I found {len(results)} matches for '{query}'.",
        "Here are the most relevant excerpts:"
    ]

    for result in top_results:
        excerpt = result['context']
        if len(excerpt) > 180:
            excerpt = excerpt[:177].rsplit(' ', 1)[0] + '...'
        response_lines.append(f"Page {result['page']}: {excerpt}")

    if len(results) > len(top_results):
        response_lines.append(f"And {len(results) - len(top_results)} more matches in the document.")

    lines = [
        f"PDF: {info['filename']} ({info['pages']} pages)",
        f"Matches: {len(results)}",
        f"Title: {info['title']}",
        f"Author: {info['author']}",
        *[f"P{result['page']}: {result['context'][:60]}..." for result in top_results]
    ]
    pdf_query.set_overlay_data(info['title'] or info['filename'], str(best_pdf), lines)
    return "\n".join(response_lines)

def list_pdfs() -> dict:
    """List available PDFs."""
    pdf_files = pdf_query.find_pdfs()

    if not pdf_files:
        return {"speech": "No PDF files found in common directories (Desktop, Documents, Downloads).", "overlay": None}

    file_list = [str(pdf) for pdf in pdf_files]
    speech = f"I found {len(pdf_files)} PDF files. Select one from the HUD or upload a new document."
    return {"speech": speech, "pdf_list": file_list}

def handle_pdf_command(command: str) -> str | dict | None:
    """Handle PDF-related commands."""
    cmd = command.lower()

    if any(word in cmd for word in ["query", "search", "find"]) and "pdf" in cmd:
        speech = query_pdf(cmd)
        return {"speech": speech, "overlay": pdf_query.get_overlay_data()}
    elif any(x in cmd for x in ["list pdf", "show pdf", "pdf files", "browse pdf", "available pdf", "pdf list"]):
        return list_pdfs()
    elif "pdf" in cmd and any(x in cmd for x in ["ask", "about", "browse", "select", "open", "choose", "document", "file"]):
        return list_pdfs()
    elif any(x in cmd for x in ["upload pdf", "upload document", "open pdf file", "upload file", "select pdf"]):
        return {"speech": "Please select a PDF file to upload.", "upload_prompt": True}
    elif any(x in cmd for x in ["close overlay", "hide overlay", "close document", "hide document", "close pdf"]):
        pdf_query.clear_overlay_data()
        return {"speech": "Document overlay closed.", "overlay": None}

    return None