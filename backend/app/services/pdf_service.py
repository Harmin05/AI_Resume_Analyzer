import io
import re
import pdfplumber
from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect
from pdfminer.pdfparser import PDFSyntaxError
from pdfminer.pdftypes import PDFException
from pdfplumber.utils.exceptions import MalformedPDFException, PdfminerException

MIN_EXTRACTED_CHARS = 50

# Matches common standalone page-number footers/headers (avoids 4-digit years).
_PAGE_NUMBER_RE = re.compile(
    r"^(?:page\s+\d+(?:\s*(?:of|/)\s*\d+)?|\d+\s*/\s*\d+|[-–—]\s*\d+\s*[-–—]|\d{1,3})$",
    re.IGNORECASE,
)


class PDFExtractionError(ValueError):
    """Raised when text cannot be extracted from a PDF."""


def clean_text(raw: str) -> str:
    """Normalize whitespace and strip standalone page-number lines."""
    normalized = raw.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\xa0", " ").replace("\u200b", "")

    cleaned_lines: list[str] = []
    for line in normalized.split("\n"):
        collapsed = re.sub(r"[ \t]+", " ", line).strip()
        if collapsed and _PAGE_NUMBER_RE.match(collapsed):
            continue
        cleaned_lines.append(collapsed)

    joined = "\n".join(cleaned_lines)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()


def _is_encrypted_error(exc: BaseException) -> bool:
    """Check whether a pdfplumber/pdfminer exception indicates an encrypted PDF."""
    inner = exc.args[0] if isinstance(exc, PdfminerException) and exc.args else exc
    if isinstance(inner, (PDFPasswordIncorrect, PDFEncryptionError)):
        return True
    msg = str(exc).lower()
    return "password" in msg or "encrypt" in msg


def extract_text(data: bytes) -> str:
    """Extract and clean text page by page from raw PDF bytes."""
    if not data:
        raise PDFExtractionError("PDF file is empty")

    try:
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            if not pdf.pages:
                raise PDFExtractionError("PDF contains no pages")
            pages = [(page.extract_text() or "") for page in pdf.pages]
    except PDFExtractionError:
        raise
    except (
        PdfminerException,
        MalformedPDFException,
        PDFPasswordIncorrect,
        PDFEncryptionError,
        PDFSyntaxError,
        PDFException,
        OSError,
        TypeError,
    ) as exc:
        if _is_encrypted_error(exc):
            raise PDFExtractionError(
                "PDF is password-protected or encrypted and cannot be read"
            ) from exc
        raise PDFExtractionError(
            "Unable to read PDF file (corrupted or unsupported format)"
        ) from exc

    text = clean_text("\n".join(pages))
    if len(text) < MIN_EXTRACTED_CHARS:
        raise PDFExtractionError(
            "No readable text found (this may be a scanned or image-only PDF)"
        )
    return text
