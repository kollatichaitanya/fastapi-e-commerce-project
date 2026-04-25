import re
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.models.cart import Cart, CartItem
from app.models.catalog import Product
from app.models.user import User
from app.schemas.chatbot import (
    ChatbotCartItemSummary,
    ChatbotCartSummary,
    ChatbotMessageResponse,
    ChatbotProductSuggestion,
)
from app.utils.money import money

GREETING_WORDS = {"hello", "hi", "hey", "namaste"}
CART_WORDS = {"cart", "checkout", "basket"}
SEARCH_HINTS = {
    "best",
    "budget",
    "buy",
    "catalog",
    "cheap",
    "find",
    "looking",
    "price",
    "product",
    "products",
    "recommend",
    "search",
    "shop",
    "show",
    "suggest",
}
STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "at",
    "about",
    "available",
    "below",
    "best",
    "buy",
    "can",
    "catalog",
    "cheap",
    "do",
    "find",
    "for",
    "from",
    "have",
    "help",
    "i",
    "in",
    "is",
    "items",
    "looking",
    "me",
    "my",
    "need",
    "of",
    "on",
    "please",
    "price",
    "prices",
    "product",
    "products",
    "recommend",
    "search",
    "show",
    "shop",
    "something",
    "stock",
    "suggest",
    "tell",
    "than",
    "that",
    "the",
    "to",
    "under",
    "want",
    "what",
    "which",
    "with",
    "you",
    "your",
}


def _extract_price_filters(message: str) -> tuple[Decimal | None, Decimal | None]:
    normalized_message = message.lower()
    between_match = re.search(
        r"between\s+\$?(\d+(?:\.\d+)?)\s+(?:and|to)\s+\$?(\d+(?:\.\d+)?)",
        normalized_message,
    )
    if between_match:
        first = money(between_match.group(1))
        second = money(between_match.group(2))
        return min(first, second), max(first, second)

    min_price = None
    max_price = None

    min_match = re.search(r"(?:over|above|more than|at least)\s+\$?(\d+(?:\.\d+)?)", normalized_message)
    if min_match:
        min_price = money(min_match.group(1))

    max_match = re.search(r"(?:under|below|less than|cheaper than)\s+\$?(\d+(?:\.\d+)?)", normalized_message)
    if max_match:
        max_price = money(max_match.group(1))

    return min_price, max_price


def _tokenize(message: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", message.lower())
    return [token for token in tokens if token not in STOPWORDS and not token.isdigit()]


def _short_description(description: str | None) -> str | None:
    if not description:
        return None
    trimmed = " ".join(description.split())
    if len(trimmed) <= 140:
        return trimmed
    return f"{trimmed[:137].rstrip()}..."


def _build_reason(
    product: Product,
    matched_terms: list[str],
    min_price: Decimal | None,
    max_price: Decimal | None,
) -> str:
    reasons: list[str] = []

    if matched_terms:
        reasons.append(f"matches {', '.join(matched_terms[:2])}")
    if max_price is not None:
        reasons.append(f"fits under {product.currency} {money(max_price)}")
    if min_price is not None:
        reasons.append(f"sits above {product.currency} {money(min_price)}")
    reasons.append("is in stock" if product.inventory > 0 else "is currently out of stock")

    sentence = ", ".join(reasons[:3])
    return f"{sentence[0].upper()}{sentence[1:]}."


def _suggested_prompts() -> list[str]:
    return [
        "Show audio products under 100",
        "What is in my cart?",
        "Recommend the best in-stock products",
    ]


def _product_sort_key(
    product: Product,
    matched_count: int,
    message: str,
) -> tuple:
    lowered = message.lower()
    if any(word in lowered for word in {"budget", "cheap", "lowest", "under", "below", "affordable"}):
        return (product.price, -product.rating, product.name.lower())

    if "best" in lowered or "top rated" in lowered or "top-rated" in lowered:
        return (-product.rating, product.price, product.name.lower())

    return (-matched_count, -(1 if product.inventory > 0 else 0), -product.rating, product.price, product.name.lower())


async def _search_products(
    session: AsyncSession,
    message: str,
    max_results: int,
) -> list[tuple[Product, list[str]]]:
    lowered = message.lower()
    search_terms = _tokenize(message)
    min_price, max_price = _extract_price_filters(message)
    in_stock_only = "in stock" in lowered or "available" in lowered

    stmt = (
        select(Product)
        .options(selectinload(Product.category), selectinload(Product.images))
        .where(Product.is_active.is_(True))
    )
    products = list((await session.scalars(stmt)).all())

    matches: list[tuple[Product, list[str]]] = []
    for product in products:
        if in_stock_only and product.inventory <= 0:
            continue
        if min_price is not None and product.price < min_price:
            continue
        if max_price is not None and product.price > max_price:
            continue

        searchable = " ".join(
            value
            for value in [
                product.name,
                product.description or "",
                product.sku,
                product.category.name if product.category else "",
            ]
            if value
        ).lower()
        matched_terms = [term for term in search_terms if term in searchable]

        if search_terms and not matched_terms:
            continue

        matches.append((product, matched_terms))

    matches.sort(key=lambda item: _product_sort_key(item[0], len(item[1]), message))
    return matches[:max_results]


async def _load_cart_summary(session: AsyncSession, user: User) -> ChatbotCartSummary:
    cart = await session.scalar(
        select(Cart)
        .options(selectinload(Cart.items).selectinload(CartItem.product))
        .where(Cart.user_id == user.id)
    )

    currency = get_settings().default_currency
    if not cart or not cart.items:
        return ChatbotCartSummary(item_count=0, subtotal=money(0), currency=currency, items=[])

    item_summaries: list[ChatbotCartItemSummary] = []
    subtotal = money(0)
    item_count = 0

    for item in cart.items:
        line_total = money(item.unit_price_snapshot * item.quantity)
        subtotal += line_total
        item_count += item.quantity
        product_name = item.product.name if item.product else "Unavailable product"
        if item.product:
            currency = item.product.currency
        item_summaries.append(
            ChatbotCartItemSummary(
                product_id=item.product_id,
                product_name=product_name,
                quantity=item.quantity,
                line_total=line_total,
            )
        )

    return ChatbotCartSummary(
        item_count=item_count,
        subtotal=money(subtotal),
        currency=currency,
        items=item_summaries,
    )


def _build_greeting_response() -> ChatbotMessageResponse:
    return ChatbotMessageResponse(
        intent="greeting",
        reply="Hi! I can help you find products, compare prices, and summarize your cart.",
        suggested_prompts=_suggested_prompts(),
    )


def _build_help_response() -> ChatbotMessageResponse:
    return ChatbotMessageResponse(
        intent="help",
        reply="Ask me about products, prices, stock, or your cart and I will turn the catalog data into quick recommendations.",
        suggested_prompts=_suggested_prompts(),
    )


async def create_chatbot_reply(
    session: AsyncSession,
    message: str,
    max_results: int,
    current_user: User | None = None,
) -> ChatbotMessageResponse:
    normalized_message = " ".join(message.split())
    lowered = normalized_message.lower()

    if lowered in GREETING_WORDS:
        return _build_greeting_response()

    if any(word in lowered for word in CART_WORDS):
        if current_user is None:
            return ChatbotMessageResponse(
                intent="cart_summary",
                reply="Sign in first if you want a personalized cart summary. I can still help you search the catalog right now.",
                suggested_prompts=_suggested_prompts(),
            )

        cart = await _load_cart_summary(session, current_user)
        if cart.item_count == 0:
            return ChatbotMessageResponse(
                intent="cart_summary",
                reply="Your cart is empty right now. Ask me for recommendations and I will help you choose something to add.",
                cart=cart,
                suggested_prompts=_suggested_prompts(),
            )

        first_item = cart.items[0]
        reply = (
            f"You currently have {cart.item_count} item(s) in your cart totaling "
            f"{cart.currency} {cart.subtotal}. {first_item.product_name} x{first_item.quantity} is ready for checkout."
        )
        return ChatbotMessageResponse(
            intent="cart_summary",
            reply=reply,
            cart=cart,
            suggested_prompts=[
                "Recommend a complementary product",
                "Show in-stock products under 100",
                "Help me choose the best product in this category",
            ],
        )

    should_search = bool(_tokenize(normalized_message)) or any(hint in lowered for hint in SEARCH_HINTS)
    if should_search:
        min_price, max_price = _extract_price_filters(normalized_message)
        matches = await _search_products(session, normalized_message, max_results)
        if not matches:
            return ChatbotMessageResponse(
                intent="product_search",
                reply="I could not find an active product that matches that request. Try a category name or add a price range like 'under 100'.",
                suggested_prompts=_suggested_prompts(),
            )

        suggestions = [
            ChatbotProductSuggestion(
                id=product.id,
                name=product.name,
                sku=product.sku,
                category_name=product.category.name if product.category else "Uncategorized",
                price=money(product.price),
                currency=product.currency,
                rating=money(product.rating),
                inventory=product.inventory,
                in_stock=product.inventory > 0,
                reason=_build_reason(product, matched_terms, min_price, max_price),
                description=_short_description(product.description),
            )
            for product, matched_terms in matches
        ]

        top_product = suggestions[0]
        if max_price is not None and min_price is not None:
            price_hint = f" between {top_product.currency} {min_price} and {top_product.currency} {max_price}"
        elif max_price is not None:
            price_hint = f" under {top_product.currency} {max_price}"
        elif min_price is not None:
            price_hint = f" above {top_product.currency} {min_price}"
        else:
            price_hint = ""

        reply = (
            f"I found {len(suggestions)} product(s){price_hint}. "
            f"A strong match is {top_product.name} at {top_product.currency} {top_product.price} with a {top_product.rating} rating."
        )
        return ChatbotMessageResponse(
            intent="product_search",
            reply=reply,
            products=suggestions,
            suggested_prompts=[
                "Show cheaper options",
                "What is in stock right now?",
                "Compare the best products under 100",
            ],
        )

    return _build_help_response()
