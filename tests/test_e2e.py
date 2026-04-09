from decimal import Decimal

import pytest


def as_decimal(value) -> Decimal:
    return Decimal(str(value))


@pytest.mark.asyncio
async def test_advanced_checkout_flow(client, admin_user):
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@test.com", "password": "adminpass123"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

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
            "image_urls": ["https://example.com/headphones.jpg"],
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["id"]

    coupon_response = await client.post(
        "/api/v1/admin/coupons",
        headers=admin_headers,
        json={
            "code": "WELCOME10",
            "description": "Launch discount",
            "discount_type": "percent",
            "discount_value": "10",
            "minimum_order_amount": "100",
        },
    )
    assert coupon_response.status_code == 201

    register_response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "customer@test.com",
            "full_name": "Customer One",
            "password": "customer123",
        },
    )
    assert register_response.status_code == 201
    customer_token = register_response.json()["access_token"]
    customer_headers = {"Authorization": f"Bearer {customer_token}"}

    cart_response = await client.post(
        "/api/v1/cart/items",
        headers=customer_headers,
        json={"product_id": product_id, "quantity": 3},
    )
    assert cart_response.status_code == 201
    cart_payload = cart_response.json()
    assert cart_payload["item_count"] == 3
    assert as_decimal(cart_payload["subtotal"]) == Decimal("239.97")

    checkout_response = await client.post(
        "/api/v1/orders/checkout",
        headers=customer_headers,
        json={
            "coupon_code": "WELCOME10",
            "payment_provider": "manual",
            "shipping_address": {
                "full_name": "Customer One",
                "email": "customer@test.com",
                "phone": "9999999999",
                "line1": "123 Test Street",
                "city": "Kolkata",
                "state": "WB",
                "postal_code": "700001",
                "country": "India",
            },
        },
    )
    assert checkout_response.status_code == 201
    order = checkout_response.json()
    assert order["coupon_code"] == "WELCOME10"
    assert as_decimal(order["subtotal"]) == Decimal("239.97")
    assert as_decimal(order["discount_total"]) == Decimal("24.00")
    assert as_decimal(order["tax_total"]) == Decimal("17.28")
    assert as_decimal(order["shipping_total"]) == Decimal("0.00")
    assert as_decimal(order["grand_total"]) == Decimal("233.25")

    orders_response = await client.get("/api/v1/orders", headers=customer_headers)
    assert orders_response.status_code == 200
    assert len(orders_response.json()) == 1

    product_after_order = await client.get(f"/api/v1/catalog/products/{product_id}")
    assert product_after_order.status_code == 200
    assert product_after_order.json()["inventory"] == 7

    dashboard_before_payment = await client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert dashboard_before_payment.status_code == 200
    assert dashboard_before_payment.json()["pending_orders"] == 1
    assert dashboard_before_payment.json()["paid_orders"] == 0
    assert dashboard_before_payment.json()["top_products"][0]["quantity_sold"] == 3

    update_order = await client.patch(
        f"/api/v1/admin/orders/{order['id']}",
        headers=admin_headers,
        json={"payment_status": "paid", "transaction_id": "txn_123"},
    )
    assert update_order.status_code == 200

    dashboard_after_payment = await client.get("/api/v1/admin/dashboard", headers=admin_headers)
    assert dashboard_after_payment.status_code == 200
    assert dashboard_after_payment.json()["paid_orders"] == 1
    assert as_decimal(dashboard_after_payment.json()["revenue_total"]) == Decimal("233.25")
