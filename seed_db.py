"""
Seed the SQL database with products from products.json.
Usage:
    python seed_db.py
"""
import json
from pathlib import Path

from db import SessionLocal, engine
from models import Base, Product, Variant


def seed():
    Base.metadata.create_all(bind=engine)

    data = json.loads(Path("products.json").read_text())
    if not data:
        print("No products found in products.json")
        return

    with SessionLocal() as db:
        db.query(Variant).delete()
        db.query(Product).delete()
        db.commit()

        for p in data:
            product = Product(
                id=p["id"],
                name=p["name"],
                description=p["description"],
                material=p["material"],
                use_case=p["use_case"],
            )
            for v in p.get("variants", []):
                product.variants.append(
                    Variant(
                        id=v["id"],
                        title=v["title"],
                        price_per_unit=v["price_per_unit"],
                        min_qty=v["min_qty"],
                    )
                )
            db.add(product)

        db.commit()
        print(f"Seeded {len(data)} products.")


if __name__ == "__main__":
    seed()
