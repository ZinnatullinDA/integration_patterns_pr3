"""Demonstration warehouse with fixed stock; no reservations or persistence."""

from fastapi import FastAPI, HTTPException, Query

app = FastAPI(title="Демонстрационный склад")
STOCK = {"P-42": 10}


@app.get("/v1/parts/{sku}/availability")
async def availability(sku: str, quantity: int = Query(gt=0)) -> dict[str, object]:
    if sku not in STOCK:
        raise HTTPException(status_code=404, detail="Unknown SKU")
    return {"sku": sku, "quantity": quantity, "available": STOCK[sku] >= quantity}
