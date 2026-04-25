from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class ChatbotConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatbotMessageRequest(BaseModel):
    message: str = Field(min_length=2, max_length=500)
    max_results: int = Field(default=3, ge=1, le=10)
    conversation: list[ChatbotConversationMessage] = Field(default_factory=list, max_length=8)


class ChatbotProductSuggestion(BaseModel):
    id: int
    name: str
    sku: str
    category_name: str
    price: Decimal
    currency: str
    rating: Decimal
    inventory: int
    in_stock: bool
    reason: str
    description: str | None = None


class ChatbotCartItemSummary(BaseModel):
    product_id: int
    product_name: str
    quantity: int
    line_total: Decimal


class ChatbotCartSummary(BaseModel):
    item_count: int
    subtotal: Decimal
    currency: str
    items: list[ChatbotCartItemSummary] = Field(default_factory=list)


class ChatbotMessageResponse(BaseModel):
    intent: Literal["greeting", "product_search", "cart_summary", "help"]
    reply: str
    provider: Literal["openai", "fallback"] = "fallback"
    model: str | None = None
    products: list[ChatbotProductSuggestion] = Field(default_factory=list)
    cart: ChatbotCartSummary | None = None
    suggested_prompts: list[str] = Field(default_factory=list)
