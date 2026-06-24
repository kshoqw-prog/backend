from django import template
from django.contrib.auth import get_user_model
from django.db.models import Count, Sum

from strikezone.apps.orders.models import Order
from strikezone.apps.products.models import Product


register = template.Library()


@register.inclusion_tag("admin/includes/dashboard_overview.html")
def strikezone_dashboard():
    user_model = get_user_model()

    total_products = Product.objects.count()
    in_stock_products = Product.objects.filter(in_stock=True).count()
    out_of_stock_products = total_products - in_stock_products

    total_orders = Order.objects.count()
    pending_orders = Order.objects.filter(status="pending").count()
    confirmed_orders = Order.objects.filter(status="confirmed").count()
    total_revenue = Order.objects.aggregate(total=Sum("total"))["total"] or 0

    recent_orders = Order.objects.order_by("-created_at")[:5]
    recent_users = user_model.objects.order_by("-date_joined")[:5]
    top_categories = list(
        Product.objects.values("category")
        .annotate(total=Count("id"))
        .order_by("-total", "category")[:4]
    )

    return {
        "total_products": total_products,
        "in_stock_products": in_stock_products,
        "out_of_stock_products": out_of_stock_products,
        "total_orders": total_orders,
        "pending_orders": pending_orders,
        "confirmed_orders": confirmed_orders,
        "total_revenue": total_revenue,
        "total_users": user_model.objects.count(),
        "recent_orders": recent_orders,
        "recent_users": recent_users,
        "top_categories": top_categories,
    }
