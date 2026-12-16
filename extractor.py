"""Public redeem-code extractor for Trigger Rewards.

Only explicitly labelled public promo/redeem/gift/voucher codes inside
triple-backtick blocks are accepted. No account credentials, passwords,
session tokens, authentication tokens, or attachments are extracted.
"""
from __future__ import annotations

import re
from typing import Any

FENCED_BLOCK_RE = re.compile(r"```(?:[A-Za-z0-9_-]+)?[ \t]*\n?(.*?)```", re.DOTALL)
PUBLIC_LABEL_RE = re.compile(
    r"\b(public\s+)?(redeem|promo|promotion|gift|voucher)\s+codes?\b",
    re.IGNORECASE,
)
SAFE_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{4,64}$")


class ExtractError(ValueError):
    """Raised when a message does not contain an eligible public code."""


def _message_embeds(message: Any) -> list[Any]:
    embeds = list(getattr(message, "embeds", None) or [])
    snapshots = (
        getattr(message, "message_snapshots", None)
        or getattr(message, "snapshots", None)
        or []
    )
    for snapshot in snapshots:
        original = getattr(snapshot, "message", snapshot)
        for embed in getattr(original, "embeds", None) or []:
            if embed not in embeds:
                embeds.append(embed)
    return embeds


def _embed_text(embed: Any) -> str:
    parts = [
        str(getattr(embed, "title", "") or ""),
        str(getattr(embed, "description", "") or ""),
    ]
    for field in getattr(embed, "fields", None) or []:
        parts.append(str(getattr(field, "name", "") or ""))
        parts.append(str(getattr(field, "value", "") or ""))
    return "\n".join(parts)


def _message_texts(message: Any) -> list[str]:
    """Collect ordinary message text and embed text, including snapshots."""
    texts: list[str] = []
    content = getattr(message, "content", None)
    if content:
        texts.append(str(content))

    for embed in _message_embeds(message):
        texts.append(_embed_text(embed))

    snapshots = (
        getattr(message, "message_snapshots", None)
        or getattr(message, "snapshots", None)
        or []
    )
    for snapshot in snapshots:
        original = getattr(snapshot, "message", snapshot)
        snapshot_content = getattr(original, "content", None)
        if snapshot_content:
            texts.append(str(snapshot_content))

    return texts


def extract_public_codes_from_message(message: Any) -> list[str]:
    """Return unique public codes found only inside labelled fenced blocks."""
    # Status-only Hypixel/Donut posts may include a fenced authentication-like
    # blob. Recognise the post format without reading or extracting its contents.
    status_post_re = re.compile(
        r"(?is)hypixel.{0,150}\\bblocked\\b.{0,250}donut.{0,150}\\bbanned\\b"
    )
    texts = _message_texts(message)

    # A recognised status report is deliberately a quiet no-op, regardless of
    # whether Discord supplied it as message content or an embed.
    if any(
        status_post_re.search(text) and FENCED_BLOCK_RE.search(text)
        for text in texts
    ):
        return []

    results: list[str] = []
    seen: set[str] = set()

    for text in texts:
        if not PUBLIC_LABEL_RE.search(text):
            continue

        for block in FENCED_BLOCK_RE.findall(text):
            candidate = block.strip()
            # Require exactly one code on a single line.
            if "\\n" in candidate or "\\r" in candidate:
                continue
            if not SAFE_CODE_RE.fullmatch(candidate):
                continue
            key = candidate.casefold()
            if key not in seen:
                seen.add(key)
                results.append(candidate)

    if not results:
        raise ExtractError(
            "No labelled public redeem code was found inside a triple-backtick block."
        )
    return results
