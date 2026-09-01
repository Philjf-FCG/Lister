"""Compares the user's live Vinted listings (scraped by the extension, since Vinted
has no API) against their live eBay listings (via eBay's Trading API), and lets
the user import anything missing on eBay straight into Lister's normal review
pipeline - it becomes a regular draft_pending listing, same as photo-sourced ones,
so it still goes through Ollama copy generation and human review before posting.
"""
import difflib
import json

import httpx
from fastapi import APIRouter, HTTPException

from app import ebay_client
from app.db import get_connection
from app.ollama_client import generate_listing_copy
from app.schemas import VintedItemIn, VintedItemOut

router = APIRouter(prefix="/sync", tags=["sync"])

_MATCH_THRESHOLD = 0.6


def _normalize(title: str) -> str:
    return " ".join(title.lower().split())


def _best_match_ratio(title: str, candidates: list[str]) -> float:
    norm = _normalize(title)
    if not candidates:
        return 0.0
    return max(difflib.SequenceMatcher(None, norm, _normalize(c)).ratio() for c in candidates)


@router.post("/vinted/items")
def upsert_vinted_items(items: list[VintedItemIn]):
    """Extension posts whatever it scraped from the Vinted listings page here."""
    with get_connection() as conn:
        for item in items:
            conn.execute(
                """INSERT INTO vinted_items (url, title, price, photo_url)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(url) DO UPDATE SET title = excluded.title,
                        price = excluded.price, photo_url = excluded.photo_url""",
                (item.url, item.title, item.price, item.photo_url),
            )
    return {"status": "ok", "count": len(items)}


@router.get("/vinted/items", response_model=list[VintedItemOut])
def list_vinted_items(check_ebay: bool = True):
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM vinted_items ORDER BY scraped_at DESC").fetchall()

    ebay_titles: list[str] = []
    if check_ebay and rows:
        try:
            ebay_titles = ebay_client.get_active_listing_titles()
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    results = []
    for row in rows:
        data = dict(row)
        on_ebay = bool(data["imported_listing_id"]) or (
            check_ebay and _best_match_ratio(data["title"], ebay_titles) >= _MATCH_THRESHOLD
        )
        results.append(VintedItemOut(**data, on_ebay=on_ebay))
    return results


@router.post("/vinted/import/{vinted_item_id}")
def import_vinted_item(vinted_item_id: int, item_hint: str | None = None):
    """Runs the scraped Vinted photo through the normal Ollama copy generator and
    creates a regular draft_pending eBay listing - same review flow as everything else."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM vinted_items WHERE id = ?", (vinted_item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Vinted item not found")
    if not row["photo_url"]:
        raise HTTPException(status_code=400, detail="This item has no photo URL to work from")

    try:
        with httpx.Client(timeout=30, follow_redirects=True) as client:
            photo_resp = client.get(row["photo_url"])
            photo_resp.raise_for_status()
            image_bytes = photo_resp.content
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Couldn't fetch Vinted photo: {exc}") from exc

    hint = item_hint or f"Originally listed on Vinted as: {row['title']}"
    try:
        copy = generate_listing_copy(images=[image_bytes], platform="ebay", item_hint=hint, price_hint=row["price"])
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Ollama generation failed: {exc}") from exc

    with get_connection() as conn:
        cur = conn.execute(
            """INSERT INTO listings
                (photo_items, thumbnail_urls, platform, title, description, price, condition, tags, status)
               VALUES (?, ?, 'ebay', ?, ?, ?, ?, ?, 'draft_pending')""",
            (
                json.dumps([{"source": "url", "ref": row["photo_url"]}]),
                json.dumps([row["photo_url"]]),
                copy.get("title"),
                copy.get("description"),
                copy.get("suggested_price_gbp") or row["price"],
                copy.get("condition"),
                copy.get("tags"),
            ),
        )
        listing_id = cur.lastrowid
        conn.execute("UPDATE vinted_items SET imported_listing_id = ? WHERE id = ?", (listing_id, vinted_item_id))
    return {"status": "imported", "listing_id": listing_id}
