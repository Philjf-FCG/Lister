from fastapi import APIRouter, HTTPException

from app import ebay_client
from app.db import get_connection

router = APIRouter(prefix="/ebay", tags=["ebay"])


@router.get("/status")
def ebay_status():
    return {"connected": ebay_client.is_connected()}


@router.get("/category-suggestions")
def category_suggestions(q: str):
    try:
        return ebay_client.get_category_suggestions(q)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/listings/{listing_id}/push")
def push_listing_to_ebay(listing_id: int, category_id: str):
    """Creates a real eBay draft (an unpublished offer) for this listing via the
    official Sell API - never calls the publish endpoint, so it only ever shows up
    under Seller Hub > Drafts for the seller to review and list themselves."""
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM listings WHERE id = ?", (listing_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Listing not found")
    if row["platform"] != "ebay":
        raise HTTPException(status_code=400, detail="This listing isn't targeted at eBay")

    sku = f"lister-{listing_id}"
    try:
        ebay_client.create_or_replace_inventory_item(
            sku=sku,
            title=row["title"] or "",
            description=row["description"] or "",
            condition=row["condition"] or "",
        )
        offer = ebay_client.create_offer(sku=sku, category_id=category_id, price=row["price"] or "")
    except RuntimeError as exc:
        with get_connection() as conn:
            conn.execute(
                "UPDATE listings SET status = 'failed', error = ?, updated_at = datetime('now') WHERE id = ?",
                (str(exc), listing_id),
            )
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    with get_connection() as conn:
        conn.execute(
            """UPDATE listings SET status = 'posted_as_draft', error = NULL, updated_at = datetime('now')
               WHERE id = ?""",
            (listing_id,),
        )
    return {"status": "draft_created", "offerId": offer.get("offerId"), "sku": sku}
