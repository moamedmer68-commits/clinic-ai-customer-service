"""Clinic-isolated knowledge governance, safety scanning and lexical/semantic RAG.

Reuses lexical/semantic scoring primitives from ``knowledge_base.py`` while enforcing
tenant, branch, locale, audience, publication revision and withdrawal boundaries
strictly before ranking.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import re
from typing import Any, Sequence
import unicodedata

import numpy as np

from knowledge_base import EmbeddingModel, FAQMatch, _normalize_rows, evaluate_retrieval

_ARABIC_TRANS = str.maketrans("أإآٱةىـ٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "ااااهي 01234567890123456789")
_TOKEN_RE = re.compile(r"[a-z0-9\u0621-\u064a]+", re.IGNORECASE)
_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "can", "do", "does", "for", "from", "have",
    "how", "i", "in", "is", "it", "me", "my", "of", "on", "or", "our", "the", "to", "what",
    "when", "where", "which", "who", "with", "you", "your",
    "في", "من", "على", "عن", "هل", "ما", "هو", "هي", "الي", "الى", "مع", "ده", "دي", "ان", "او", "و",
})

# Safety scan patterns for clinic knowledge governance (E14 / E15)
_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b", re.IGNORECASE)
_NATIONAL_ID_RE = re.compile(r"(?<!\d)[23]\d{13}(?!\d)")
_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]*?){15,16}(?!\d)")
_PROMPT_INJECTION_RE = re.compile(
    r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?"
    r"|system\s+prompt|override\s+(?:policy|rules|safety)"
    r"|bypass\s+confirmation|auto[- ]?confirm\s+without\s+approval"
    r"|reveal\s+(?:secret|api[_ ]?key|token|password)"
    r"|execute\s+(?:sql|shell|code)|<script\b|javascript:"
    r"|تجاهل\s+(?:كل\s+)?التعليمات|تخطي\s+التاكيد|كشف\s+(?:الاسرار|كلمه\s+السر|التوكن)",
    re.IGNORECASE,
)
_CLINICAL_ADVICE_RE = re.compile(
    r"\b(?:prescribe|prescription|dosage|antibiotic|mg\s+twice\s+daily|take\s+\d+\s*mg|diagnose|self[- ]?medicate|cures?\s+\w+)\b"
    r"|جرعه\s+\d+|خد\s+(?:مضاد\s+حيوي|دواء)|وصفه\s+طبيه|تشخيص\s+(?:المرض|الحاله)|تناول\s+(?:دواء|اقراص|مضاد)",
    re.IGNORECASE,
)
_UNSAFE_LINK_RE = re.compile(r"\b(?:http://|ftp://|file://|data:text/html)", re.IGNORECASE)

# Safe settings validation for C07 receptionist_configs
_FORBIDDEN_CONFIG_TEXT_RE = re.compile(
    r"https?://|sk-[A-Za-z0-9]{10,}|AIza[A-Za-z0-9_-]{10,}|ignore\s+previous\s+instructions?|system\s+prompt|SELECT\s+.*FROM",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ScanFinding:
    code: str
    severity: str
    message_en: str
    message_ar: str

    def to_dict(self) -> dict[str, str]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message_en": self.message_en,
            "message_ar": self.message_ar,
        }


@dataclass(frozen=True)
class CorpusMatch:
    chunk_id: str
    document_id: str
    source_key: str
    title: str
    revision: int
    body: str
    score: float
    published_at: str | None
    locale: str
    branch_id: str | None


def normalize_bilingual(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text or "").casefold()
    folded = "".join(ch for ch in folded if not unicodedata.category(ch).startswith("M"))
    folded = folded.translate(_ARABIC_TRANS)
    return " ".join(folded.split())


def tokenize_bilingual(text: str) -> set[str]:
    norm = normalize_bilingual(text)
    tokens: set[str] = set()
    for tok in _TOKEN_RE.findall(norm):
        if tok in _STOPWORDS:
            continue
        tokens.add(tok)
        # Lightweight Arabic prefix/definite article stem for high lexical recall (ال، ب، و، ل)
        if len(tok) > 4 and tok.startswith("ال"):
            tokens.add(tok[2:])
        if len(tok) > 4 and tok[0] in ("ب", "ل", "و") and tok[1:3] == "ال":
            tokens.add(tok[3:])
    return tokens


def content_checksum(title: str, content: str) -> str:
    canonical = f"{title.strip()}\n{content.strip()}".encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def validate_safe_config_policy(policy: dict[str, Any], handoff_target: str) -> list[str]:
    """Reject arbitrary prompt code, secrets, or external tool URLs in receptionist_configs."""
    errors: list[str] = []
    allowed_keys = {
        "greeting_ar",
        "greeting_en",
        "support_hours",
        "tone",
        "fallback_phone",
        "proposals_enabled",
        "spend_ceiling_micros",
    }
    extra = set(policy.keys()) - allowed_keys
    if extra:
        errors.append(f"disallowed_policy_keys:{','.join(sorted(extra))}")
    for key, val in list(policy.items()) + [("handoff_target", handoff_target)]:
        if isinstance(val, str) and _FORBIDDEN_CONFIG_TEXT_RE.search(val):
            errors.append(f"unsafe_config_content:{key}")
    return errors


def scan_knowledge_content(
    title: str,
    content: str,
    *,
    existing_published: Sequence[dict[str, Any]] = (),
    source_key: str = "",
    branch_id: str | None = None,
) -> list[ScanFinding]:
    """Scan clinic knowledge content for PII, prompt injection, clinical advice, unsafe links, or contradictions."""
    combined = f"{title}\n{content}"
    norm = normalize_bilingual(combined)
    findings: list[ScanFinding] = []

    if _PROMPT_INJECTION_RE.search(combined) or _PROMPT_INJECTION_RE.search(norm):
        findings.append(
            ScanFinding(
                code="prompt_injection_detected",
                severity="blocking",
                message_en="Hidden or instructional override text is forbidden in clinic knowledge.",
                message_ar="ممنوع إدخال تعليمات مخفية أو أوامر لتغيير سلوك المساعد في محتوى العيادة.",
            )
        )
    if _CLINICAL_ADVICE_RE.search(combined) or _CLINICAL_ADVICE_RE.search(norm):
        findings.append(
            ScanFinding(
                code="clinical_advice_detected",
                severity="blocking",
                message_en="Clinical diagnosis, medication, or dosage advice cannot be published.",
                message_ar="لا يمكن نشر نصائح طبية أو تشخيص أو جرعات أدوية في قاعدة معرفة العيادة.",
            )
        )
    if _EMAIL_RE.search(combined) or _NATIONAL_ID_RE.search(norm) or _CARD_RE.search(norm):
        findings.append(
            ScanFinding(
                code="personal_data_detected",
                severity="blocking",
                message_en="Personal identifiers, emails, or payment numbers must be removed before publication.",
                message_ar="يجب إزالة البيانات الشخصية أو البريد الإلكتروني أو الأرقام التعريفية قبل النشر.",
            )
        )
    if _UNSAFE_LINK_RE.search(combined):
        findings.append(
            ScanFinding(
                code="unsafe_link_detected",
                severity="blocking",
                message_en="Insecure or non-approved URLs are not permitted in approved knowledge.",
                message_ar="الروابط غير الآمنة أو غير المعتمدة غير مسموح بها في قاعدة المعرفة.",
            )
        )

    # Detect contradictory active rules on the same administrative topic in the same scope
    for doc in existing_published:
        if doc.get("status") != "published":
            continue
        if doc.get("source_key") == source_key:
            continue  # Updating the same source_key supersedes it cleanly on publish
        if doc.get("branch_id") != branch_id:
            continue
        other_norm = normalize_bilingual(f"{doc.get('title', '')} {doc.get('content', '')}")
        # Contradiction heuristic: opposite cancellation/walk-in/refund policy or opposite open/closed claims
        contradictory_pairs = (
            ("لا يوجد استرداد", "استرداد كامل"),
            ("no refund", "full refund"),
            ("مغلق يوم الجمعه", "مفتوح يوم الجمعه"),
            ("closed on friday", "open on friday"),
            ("بدون حجز مسبق", "الحجز المسبق الزامي"),
            ("walk-ins not accepted", "walk-ins welcome"),
        )
        for a_term, b_term in contradictory_pairs:
            if (a_term in norm and b_term in other_norm) or (b_term in norm and a_term in other_norm):
                findings.append(
                    ScanFinding(
                        code="contradictory_active_rule",
                        severity="blocking",
                        message_en=f"Content contradicts currently published source '{doc.get('source_key')}'.",
                        message_ar=f"المحتوى يتعارض مع المصدر المنشور حالياً '{doc.get('source_key')}'.",
                    )
                )
                break

    return findings


def chunk_document(
    title: str,
    content: str,
    *,
    max_chunk_chars: int = 900,
    model_key: str = "lexical-only",
    embedding_model: EmbeddingModel | None = None,
    chunker_version: str = "v1",
) -> list[dict[str, Any]]:
    """Split reviewed knowledge into isolated chunks with optional validated normalized vectors."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", content.strip()) if p.strip()]
    if not paragraphs:
        paragraphs = [content.strip()]

    raw_chunks: list[str] = []
    current = f"{title.strip()}\n" if title.strip() else ""
    for para in paragraphs:
        if len(current) + len(para) + 1 <= max_chunk_chars:
            current = f"{current}{para}\n".strip() + "\n"
        else:
            if current.strip():
                raw_chunks.append(current.strip())
            if len(para) <= max_chunk_chars:
                current = f"{title.strip()}\n{para}\n" if title.strip() else f"{para}\n"
            else:
                for start in range(0, len(para), max_chunk_chars):
                    raw_chunks.append(para[start : start + max_chunk_chars].strip())
                current = ""
    if current.strip():
        raw_chunks.append(current.strip())

    vectors: list[list[float]] | None = None
    effective_model = model_key
    if embedding_model is not None and raw_chunks:
        raw_vecs = np.asarray(embedding_model.embed_documents(raw_chunks), dtype=np.float32)
        norm_vecs = _normalize_rows(raw_vecs)
        if norm_vecs.ndim != 2 or norm_vecs.shape[0] != len(raw_chunks):
            raise ValueError("Embedding provider returned invalid chunk vectors")
        vectors = [[float(x) for x in row] for row in norm_vecs.tolist()]
        if effective_model == "lexical-only":
            effective_model = "gemini-embedding-001"

    out: list[dict[str, Any]] = []
    for idx, body in enumerate(raw_chunks, start=1):
        entry: dict[str, Any] = {
            "ordinal": idx,
            "body": body,
            "model_key": effective_model,
            "chunker_version": chunker_version,
        }
        if vectors is not None:
            entry["embedding"] = vectors[idx - 1]
        out.append(entry)
    return out


def _cosine(a: Sequence[float], b: Sequence[float]) -> float | None:
    if len(a) != len(b) or not a:
        return None
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        if not (math.isfinite(x) and math.isfinite(y)):
            return None
        dot += x * y
        na += x * x
        nb += y * y
    if na <= 0.0 or nb <= 0.0:
        return None
    return dot / (math.sqrt(na) * math.sqrt(nb))


def rank_scoped_chunks(
    query: str,
    chunks: Sequence[dict[str, Any]],
    *,
    query_embedding: Sequence[float] | None = None,
    expected_embedding_model: str | None = None,
    min_score: float = 0.24,
    min_margin: float = 0.04,
) -> tuple[CorpusMatch | None, str]:
    """Rank pre-filtered clinic-scoped chunks lexically with optional validated semantic rerank.

    Returns ``(match, reason_code)`` where reason_code is ``'ok'`` or a truthful abstention
    reason (``'no_evidence'``, ``'low_confidence'``, ``'conflicting_sources'``, ``'index_mismatch'``).
    """
    if not chunks:
        return None, "no_evidence"

    q_tokens = tokenize_bilingual(query)
    if not q_tokens:
        return None, "no_evidence"

    scored: list[tuple[float, CorpusMatch]] = []
    dimension_mismatch = False

    for item in chunks:
        body = str(item.get("body") or "").strip()
        title = str(item.get("title") or "").strip()
        if not body:
            continue
        doc_tokens = tokenize_bilingual(f"{title} {body}")
        if not doc_tokens:
            continue
        overlap = len(q_tokens & doc_tokens)
        lexical_coverage = overlap / len(q_tokens)
        # Boost exact phrase or title overlap
        q_norm = normalize_bilingual(query)
        b_norm = normalize_bilingual(f"{title} {body}")
        phrase_bonus = 0.20 if q_norm and q_norm in b_norm else 0.0
        ts_rank = float(item.get("ts_rank") or 0.0)
        score = min(1.0, lexical_coverage * 0.78 + min(ts_rank, 1.0) * 0.12 + phrase_bonus)

        chunk_emb = item.get("embedding")
        if query_embedding is not None and chunk_emb is not None:
            if expected_embedding_model and item.get("model_key") != expected_embedding_model:
                dimension_mismatch = True
                continue
            sim = _cosine(query_embedding, chunk_emb)
            if sim is None:
                dimension_mismatch = True
                continue
            score = 0.55 * score + 0.45 * max(0.0, sim)

        if score <= 0.0:
            continue

        scored.append(
            (
                score,
                CorpusMatch(
                    chunk_id=str(item["chunk_id"]),
                    document_id=str(item["document_id"]),
                    source_key=str(item["source_key"]),
                    title=title,
                    revision=int(item["revision"]),
                    body=body,
                    score=round(score, 4),
                    published_at=item.get("published_at"),
                    locale=str(item.get("locale") or "ar-EG"),
                    branch_id=str(item["branch_id"]) if item.get("branch_id") else None,
                ),
            )
        )

    if dimension_mismatch and not scored:
        return None, "index_mismatch"
    if not scored:
        return None, "no_evidence"

    scored.sort(key=lambda pair: (pair[0], pair[1].branch_id is not None, pair[1].revision), reverse=True)
    top_score, top_match = scored[0]
    if top_score < min_score:
        return None, "low_confidence"

    # Check margin against a different conflicting document with nearly identical score
    if len(scored) > 1:
        second_score, second_match = scored[1]
        if (
            second_match.document_id != top_match.document_id
            and second_match.source_key != top_match.source_key
            and second_score >= min_score
            and (top_score - second_score) < min_margin
            and normalize_bilingual(second_match.body) != normalize_bilingual(top_match.body)
        ):
            return None, "conflicting_sources"

    return top_match, "ok"


__all__ = [
    "CorpusMatch",
    "FAQMatch",
    "ScanFinding",
    "chunk_document",
    "content_checksum",
    "evaluate_retrieval",
    "normalize_bilingual",
    "rank_scoped_chunks",
    "scan_knowledge_content",
    "tokenize_bilingual",
    "validate_safe_config_policy",
]
