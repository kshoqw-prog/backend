from django import forms
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from .models import COURIER_DELIVERY_TYPES, PICKUP_DELIVERY_TYPES, Order, OrderItem


class OrderAdminForm(forms.ModelForm):
    courier_arrival_at = forms.DateTimeField(
        required=False,
        input_formats=[
            "%Y-%m-%dT%H:%M",
            "%Y-%m-%d %H:%M",
            "%d.%m.%Y %H:%M",
        ],
        widget=forms.DateTimeInput(
            attrs={
                "type": "datetime-local",
                "class": "vDateTimeInput",
            },
            format="%Y-%m-%dT%H:%M",
        ),
        help_text="Для курьерской доставки укажите дату и время прибытия курьера.",
    )

    class Meta:
        model = Order
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk and self.instance.courier_arrival_at:
            self.initial["courier_arrival_at"] = self.instance.courier_arrival_at.strftime("%Y-%m-%dT%H:%M")

    def clean(self):
        cleaned_data = super().clean()
        delivery_type = cleaned_data.get("delivery_type")
        delivery_stage = cleaned_data.get("delivery_stage")
        courier_arrival_at = cleaned_data.get("courier_arrival_at")

        if delivery_type in PICKUP_DELIVERY_TYPES:
            if courier_arrival_at:
                self.add_error(
                    "courier_arrival_at",
                    "Дата прибытия курьера доступна только для курьерской и бесплатной доставки.",
                )
        elif delivery_stage:
            self.add_error(
                "delivery_stage",
                "Статус 'В пути' или 'На пункте выдачи' доступен только для Почты, СДЭК и самовывоза.",
            )

        if delivery_type in COURIER_DELIVERY_TYPES and delivery_stage:
            self.add_error(
                "delivery_stage",
                "Для курьерской доставки используйте дату прибытия курьера вместо статуса пункта выдачи.",
            )

        return cleaned_data


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["product", "product_name", "product_price", "quantity", "line_total_display"]
    can_delete = False

    @admin.display(description="Сумма")
    def line_total_display(self, obj):
        if not obj:
            return "—"
        return f"{obj.line_total} ₽"


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    form = OrderAdminForm
    list_display = [
        "open_order_link",
        "order_number",
        "status_badge",
        "delivery_control_badge",
        "courier_arrival_display",
        "formatted_total",
        "created_at",
    ]
    list_display_links = ["order_number"]
    list_filter = ["status", "delivery_type", "delivery_stage", "payment_type", "created_at"]
    search_fields = ["order_number", "first_name", "last_name", "phone", "email"]
    readonly_fields = ["order_number", "created_at", "subtotal", "total", "delivery_cost"]
    ordering = ["-created_at"]
    inlines = [OrderItemInline]
    list_per_page = 25
    save_on_top = True
    empty_value_display = "—"
    actions = ["mark_in_transit", "mark_ready_for_pickup", "clear_delivery_stage"]

    fieldsets = (
        (
            "Заказ",
            {
                "fields": ("order_number", "status", "created_at"),
            },
        ),
        (
            "Покупатель",
            {
                "fields": ("first_name", "last_name", "phone", "email", "comment"),
            },
        ),
        (
            "Доставка",
            {
                "fields": ("delivery_type", "delivery_cost", "city", "region", "zip_code", "street", "house"),
            },
        ),
        (
            "Контроль доставки",
            {
                "description": "Для Почты, СДЭК и самовывоза используйте статус пункта выдачи. Для курьерской доставки — дату прибытия курьера.",
                "fields": ("delivery_stage", "courier_arrival_at"),
            },
        ),
        (
            "Оплата",
            {
                "fields": ("payment_type", "promo_code", "promo_discount"),
            },
        ),
        (
            "Итого",
            {
                "fields": ("subtotal", "total"),
            },
        ),
    )

    @admin.display(description="Покупатель")
    def full_name(self, obj):
        return f"{obj.first_name} {obj.last_name}"

    @admin.display(description="Открыть")
    def open_order_link(self, obj):
        url = reverse("admin:orders_order_change", args=[obj.pk])
        return format_html(
            '<a class="button" href="{}" style="padding:8px 14px!important;font-size:12px;">Открыть</a>',
            url,
        )

    @admin.display(description="Статус заказа")
    def status_badge(self, obj):
        colors = {
            "pending": ("#fff3cd", "#856404"),
            "confirmed": ("#d4edda", "#155724"),
            "shipping": ("#cce5ff", "#004085"),
            "delivered": ("#d1ecf1", "#0c5460"),
            "cancelled": ("#f8d7da", "#721c24"),
        }
        bg, text = colors.get(obj.status, ("#eee", "#333"))
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;'
            'border-radius:12px;font-size:12px;font-weight:bold">{}</span>',
            bg,
            text,
            obj.get_status_display(),
        )

    @admin.display(description="Статус доставки")
    def delivery_control_badge(self, obj):
        if obj.delivery_type in PICKUP_DELIVERY_TYPES:
            if obj.delivery_stage == "in_transit":
                return format_html(
                    '<span style="background:#e0f2fe;color:#075985;padding:3px 10px;'
                    'border-radius:12px;font-size:12px;font-weight:bold">{}</span>',
                    "В пути",
                )
            if obj.delivery_stage == "ready_for_pickup":
                return format_html(
                    '<span style="background:#dcfce7;color:#166534;padding:3px 10px;'
                    'border-radius:12px;font-size:12px;font-weight:bold">{}</span>',
                    "На пункте выдачи",
                )
            return "Не указан"

        if obj.delivery_type in COURIER_DELIVERY_TYPES:
            return "Курьер"

        return "—"

    @admin.display(description="Прибытие курьера")
    def courier_arrival_display(self, obj):
        if obj.courier_arrival_at:
            return obj.courier_arrival_at.strftime("%d.%m.%Y %H:%M")
        return "—"

    @admin.display(description="Итого")
    def formatted_total(self, obj):
        return format_html("<strong>{} ₽</strong>", obj.total)

    @admin.action(description="Отметить как 'В пути'")
    def mark_in_transit(self, request, queryset):
        updated = queryset.filter(delivery_type__in=PICKUP_DELIVERY_TYPES).update(delivery_stage="in_transit")
        skipped = queryset.count() - updated
        self.message_user(
            request,
            f"Статус 'В пути' установлен для {updated} заказов." + (f" Пропущено: {skipped}." if skipped else ""),
            messages.SUCCESS,
        )

    @admin.action(description="Отметить как 'На пункте выдачи'")
    def mark_ready_for_pickup(self, request, queryset):
        updated = queryset.filter(delivery_type__in=PICKUP_DELIVERY_TYPES).update(delivery_stage="ready_for_pickup")
        skipped = queryset.count() - updated
        self.message_user(
            request,
            f"Статус 'На пункте выдачи' установлен для {updated} заказов." + (f" Пропущено: {skipped}." if skipped else ""),
            messages.SUCCESS,
        )

    @admin.action(description="Очистить статус доставки")
    def clear_delivery_stage(self, request, queryset):
        updated = queryset.update(delivery_stage="")
        self.message_user(request, f"Статус доставки очищен для {updated} заказов.", messages.SUCCESS)
