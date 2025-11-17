import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from database import create_document, get_documents, db
from schemas import Product, Order, User

app = FastAPI(title="Pinduoduo Clone Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    return {"message": "Pinduoduo Clone Backend Running"}

@app.get("/test")
def test_database():
    response = {
        "backend": "✅ Running",
        "database": "❌ Not Available",
        "database_url": None,
        "database_name": None,
        "connection_status": "Not Connected",
        "collections": []
    }
    try:
        if db is not None:
            response["database"] = "✅ Available"
            response["database_url"] = "✅ Set" if os.getenv("DATABASE_URL") else "❌ Not Set"
            response["database_name"] = db.name if hasattr(db, 'name') else "✅ Connected"
            response["connection_status"] = "Connected"
            try:
                collections = db.list_collection_names()
                response["collections"] = collections[:10]
                response["database"] = "✅ Connected & Working"
            except Exception as e:
                response["database"] = f"⚠️  Connected but Error: {str(e)[:50]}"
        else:
            response["database"] = "⚠️  Available but not initialized"
    except Exception as e:
        response["database"] = f"❌ Error: {str(e)[:50]}"
    return response

# Dashboard metrics response model
class DashboardMetrics(BaseModel):
    total_users: int
    total_products: int
    total_orders: int
    revenue: float
    top_categories: List[dict]

@app.get("/api/dashboard", response_model=DashboardMetrics)
async def get_dashboard_metrics():
    """Aggregate simple dashboard metrics from collections"""
    if db is None:
        raise HTTPException(status_code=500, detail="Database not configured")

    total_users = db["user"].count_documents({})
    total_products = db["product"].count_documents({})
    total_orders = db["order"].count_documents({})

    # Revenue aggregation
    revenue = 0.0
    try:
        pipeline = [
            {"$group": {"_id": None, "sum": {"$sum": "$total_price"}}}
        ]
        agg = list(db["order"].aggregate(pipeline))
        if agg:
            revenue = float(agg[0].get("sum", 0.0))
    except Exception:
        revenue = 0.0

    # Top categories by product count
    try:
        cat_pipeline = [
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 5}
        ]
        cats = list(db["product"].aggregate(cat_pipeline))
        top_categories = [{"category": c.get("_id") or "Unknown", "count": c.get("count", 0)} for c in cats]
    except Exception:
        top_categories = []

    return DashboardMetrics(
        total_users=int(total_users),
        total_products=int(total_products),
        total_orders=int(total_orders),
        revenue=float(revenue),
        top_categories=top_categories
    )

# Simple list endpoints for frontend tables (limited fields)
@app.get("/api/products")
async def list_products(limit: int = 20):
    docs = get_documents("product", {}, limit)
    # Convert ObjectId to string
    for d in docs:
        d["_id"] = str(d.get("_id"))
    return docs

@app.get("/api/orders")
async def list_orders(limit: int = 20):
    docs = get_documents("order", {}, limit)
    for d in docs:
        d["_id"] = str(d.get("_id"))
    return docs

@app.get("/api/users")
async def list_users(limit: int = 20):
    docs = get_documents("user", {}, limit)
    for d in docs:
        d["_id"] = str(d.get("_id"))
    return docs

if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
