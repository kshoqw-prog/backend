import random
import re

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Q
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from strikezone.apps.products.models import Product

from .models import Order, OrderItem

PROMO_CODES = {
    "STRIKE10": 0.10,
}

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]{2,}$")


def normalize_phone(phone):
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        digits = "7" + digits
    elif len(digits) == 11 and digits[0] == "8":
        digits = "7" + digits[1:]

    if len(digits) != 11 or not digits.startswith("7"):
        raise serializers.ValidationError("Введите телефон в формате +7 (999) 123-45-67")

    return f"+7 ({digits[1:4]}) {digits[4:7]}-{digits[7:9]}-{digits[9:11]}"


def validate_email_address(value):
    if not value or not EMAIL_PATTERN.match(value):
        raise serializers.ValidationError("Введите корректный email, например name@example.com")
    try:
        validate_email(value)
    except ValidationError as exc:
        raise serializers.ValidationError("Введите корректный email, например name@example.com") from exc
    return value.lower()


class OrderItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)


class OrderCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    phone = serializers.CharField()
    email = serializers.CharField()
    comment = serializers.CharField(required=False, allow_blank=True)
    delivery_type = serializers.ChoiceField(choices=["courier", "free", "cdek", "post", "pickup"])
    city = serializers.CharField()
    region = serializers.CharField(required=False, allow_blank=True)
    zip_code = serializers.CharField(required=False, allow_blank=True)
    street = serializers.CharField()
    house = serializers.CharField(required=False, allow_blank=True)
    payment_type = serializers.ChoiceField(choices=["card", "sbp", "cash", "invoice"])
    promo_code = serializers.CharField(required=False, allow_blank=True)
    items = OrderItemSerializer(many=True)

    def validate_phone(self, value):
        return normalize_phone(value)

    def validate_email(self, value):
        return validate_email_address(value)

    def validate_promo_code(self, value):
        normalized = (value or "").strip().upper()
        if normalized and normalized not in PROMO_CODES:
            raise serializers.ValidationError("Такого промокода не существует")
        return normalized

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Корзина пуста")
        return value


class OrderCreateView(APIView):
    """POST /api/orders/ — требует авторизации"""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        delivery_costs = {
            "courier": 350,
            "free": 0,
            "cdek": 400,
            "post": 300,
            "pickup": 0,
        }
        delivery_cost = delivery_costs.get(data["delivery_type"], 0)

        subtotal = 0
        items_to_create = []
        for item in data["items"]:
            try:
                product = Product.objects.get(id=item["product_id"], in_stock=True)
            except Product.DoesNotExist:
                return Response(
                    {"detail": f"Товар {item['product_id']} не найден"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            subtotal += product.price * item["quantity"]
            items_to_create.append((product, item["quantity"]))

        promo_code = data.get("promo_code", "")
        discount_rate = PROMO_CODES.get(promo_code, 0)
        discount = round(subtotal * discount_rate)
        total = subtotal + delivery_cost - discount
        order_number = f"SZ-{random.randint(10000, 99999)}"

        order = Order.objects.create(
            user=request.user,
            first_name=data["first_name"],
            last_name=data["last_name"],
            phone=data["phone"],
            email=data["email"],
            comment=data.get("comment", ""),
            delivery_type=data["delivery_type"],
            delivery_cost=delivery_cost,
            city=data["city"],
            region=data.get("region", ""),
            zip_code=data.get("zip_code", ""),
            street=data["street"],
            house=data.get("house", ""),
            payment_type=data["payment_type"],
            promo_code=promo_code,
            promo_discount=discount_rate,
            subtotal=subtotal,
            total=total,
            order_number=order_number,
        )
        for product, qty in items_to_create:
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=f"{product.brand} {product.name}",
                product_price=product.price,
                quantity=qty,
            )

        return Response(
            {
                "order_number": order.order_number,
                "total": order.total,
                "status": order.status,
            },
            status=status.HTTP_201_CREATED,
        )


class OrderHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        orders = (
            Order.objects.filter(
                Q(user=request.user) |
                Q(user__isnull=True, email=request.user.email)
            )
            .prefetch_related("items")
            .order_by("-created_at")
        )

        data = [
            {
                "id": order.id,
                "order_number": order.order_number,
                "status": order.status,
                "status_display": order.get_status_display(),
                "total": order.total,
                "subtotal": order.subtotal,
                "delivery_cost": order.delivery_cost,
                "delivery_type": order.delivery_type,
                "delivery_type_display": order.get_delivery_type_display(),
                "delivery_stage": order.delivery_stage,
                "delivery_stage_display": order.get_delivery_stage_display(),
                "courier_arrival_at": order.courier_arrival_at.isoformat() if order.courier_arrival_at else None,
                "payment_type": order.payment_type,
                "payment_type_display": order.get_payment_type_display(),
                "city": order.city,
                "street": order.street,
                "house": order.house,
                "created_at": order.created_at.isoformat(),
                "items": [
                    {
                        "id": item.id,
                        "product_name": item.product_name,
                        "product_price": item.product_price,
                        "quantity": item.quantity,
                        "line_total": item.line_total,
                    }
                    for item in order.items.all()
                ],
            }
            for order in orders
        ]

        return Response(data)


class ValidatePromoView(APIView):
    def post(self, request):
        code = request.data.get("code", "").strip().upper()
        if not code:
            return Response({"valid": False, "message": "Введите промокод"}, status=status.HTTP_200_OK)

        discount = PROMO_CODES.get(code)
        if discount:
            return Response({"valid": True, "discount": discount, "code": code, "message": "Промокод применён"})

        return Response({"valid": False, "message": "Такого промокода не существует"}, status=status.HTTP_200_OK)
