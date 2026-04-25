from decimal import Decimal

import pytest

from app.core.config import get_settings


def as_decimal(value) -> Decimal:
    return Decimal(str(value))


async def create_admin_headers(client):
    login_response = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.com", "password": "adminpass123"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def disable_openai_for_tests():
    settings = get_settings()
    settings.openai_api_key = None
    return settings


@pytest.mark.asyncio
async def test_chatbot_recommends_products_without_login(client, admin_user):
    disable_openai_for_tests()
    admin_headers = await create_admin_headers(client)

    category_response = await client.post(
        "/api/v1/catalog/categories",
        headers=admin_headers,
        json={"name": "Audio", "description": "Audio equipment"},
    )
    assert category_response.status_code == 201
    category_id = category_response.json()["id"]

    first_product = await client.post(
        "/api/v1/catalog/products",
        headers=admin_headers,
        json={
            "name": "Studio Headphones",
            "description": "Closed-back headphones for creators",
            "sku": "STUDIO-900",
            "price": "79.99",
            "inventory": 10,
            "rating": "4.80",
            "category_id": category_id,
            "image_urls": [],
        },
    )
    assert first_product.status_code == 201

    second_product = await client.post(
        "/api/v1/catalog/products",
        headers=admin_headers,
        json={
            "name": "Budget Earbuds",
            "description": "Affordable earbuds for daily listening",
            "sku": "BUDGET-100",
            "price": "29.99",
            "inventory": 25,
            "rating": "4.50",
            "category_id": category_id,
            "image_urls": [],
        },
    )
    assert second_product.status_code == 201

    chatbot_response = await client.post(
        "/api/v1/chatbot/message",
        json={"message": "Recommend audio products under 80", "max_results": 2},
    )
    assert chatbot_response.status_code == 200

    payload = chatbot_response.json()
    assert payload["intent"] == "product_search"
    assert payload["provider"] == "fallback"
    assert payload["model"] is None
    assert len(payload["products"]) == 2
    assert "I found 2 product(s) under USD 80.00." in payload["reply"]
    assert all(product["category_name"] == "Audio" for product in payload["products"])
    assert all(as_decimal(product["price"]) <= Decimal("80.00") for product in payload["products"])


@pytest.mark.asyncio
async def test_chatbot_summarizes_authenticated_cart(client, admin_user):
    disable_openai_for_tests()
    admin_headers = await create_admin_headers(client)

    category_response = await client.post(
        "/api/v1/catalog/categories",
        headers=admin_headers,
        json={"name": "Audio", "description": "Audio equipment"},
    )
    assert category_response.status_code == 201
    category_id = category_response.json()["id"]

    product_response = await client.post(
        "/api/v1/catalog/products",
        headers=admin_headers,
        json={
            "name": "Studio Headphones",
            "description": "Closed-back headphones for creators",
            "sku": "STUDIO-900",
            "price": "79.99",
            "inventory": 10,
            "rating": "4.80",
            "category_id": category_id,
            "image_urls": [],
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["id"]

    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "customer@test.com",
            "full_name": "Customer One",
            "password": "customer123",
        },
    )
    assert register_response.status_code == 201
    customer_headers = {"Authorization": f"Bearer {register_response.json()['access_token']}"}

    add_to_cart_response = await client.post(
        "/api/v1/cart/items",
        headers=customer_headers,
        json={"product_id": product_id, "quantity": 2},
    )
    assert add_to_cart_response.status_code == 201

    chatbot_response = await client.post(
        "/api/v1/chatbot/message",
        headers=customer_headers,
        json={"message": "What is in my cart?"},
    )
    assert chatbot_response.status_code == 200

    payload = chatbot_response.json()
    assert payload["intent"] == "cart_summary"
    assert payload["provider"] == "fallback"
    assert payload["cart"]["item_count"] == 2
    assert as_decimal(payload["cart"]["subtotal"]) == Decimal("159.98")
    assert payload["cart"]["items"][0]["product_name"] == "Studio Headphones"
    assert "USD 159.98" in payload["reply"]
