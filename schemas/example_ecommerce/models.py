"""SQLAlchemy models for the example e-commerce schema.

These models serve two purposes:
1. Define the DB schema (can be used with ``alembic`` for migrations).
2. Provide rich column descriptions that the LLM uses as context when
   generating SQL — the ``comment`` / ``doc`` fields are sent to the model.
"""

import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)


class Base(DeclarativeBase):
    """Shared declarative base for this schema."""


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, comment="User email address")
    name: Mapped[str] = mapped_column(String(255), comment="Full display name")
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        comment="Account creation timestamp",
    )

    orders: Mapped[list["Order"]] = relationship(back_populates="user")

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r}>"


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), comment="Product name")
    description: Mapped[str | None] = mapped_column(Text, comment="Detailed product description")
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), comment="Unit price in USD")
    stock: Mapped[int] = mapped_column(default=0, comment="Available inventory count")
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    order_items: Mapped[list["OrderItem"]] = relationship(back_populates="product")

    def __repr__(self) -> str:
        return f"<Product id={self.id} name={self.name!r}>"


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), comment="FK to users table")
    status: Mapped[str] = mapped_column(
        String(50),
        default="pending",
        comment="Order status: pending | confirmed | shipped | delivered | cancelled",
    )
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), comment="Order total in USD")
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    user: Mapped[User] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order")

    def __repr__(self) -> str:
        return f"<Order id={self.id} status={self.status!r}>"


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), comment="FK to orders table")
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), comment="FK to products table"
    )
    quantity: Mapped[int] = mapped_column(comment="Number of units ordered")
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), comment="Price at time of purchase"
    )

    order: Mapped[Order] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(back_populates="order_items")

    def __repr__(self) -> str:
        return f"<OrderItem id={self.id} product_id={self.product_id} qty={self.quantity}>"
