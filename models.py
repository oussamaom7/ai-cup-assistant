from sqlalchemy import Column, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from db import Base


class Product(Base):
    __tablename__ = "products"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    material = Column(String, nullable=False)
    use_case = Column(String, nullable=False)

    variants = relationship("Variant", back_populates="product", cascade="all, delete-orphan")


class Variant(Base):
    __tablename__ = "variants"

    id = Column(String, primary_key=True, index=True)
    product_id = Column(String, ForeignKey("products.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    price_per_unit = Column(Float, nullable=False)
    min_qty = Column(Integer, nullable=False)

    product = relationship("Product", back_populates="variants")
