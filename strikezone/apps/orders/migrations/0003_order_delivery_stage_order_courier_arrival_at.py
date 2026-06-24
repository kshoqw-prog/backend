from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0002_order_user"),
    ]

    operations = [
        migrations.AddField(
            model_name="order",
            name="courier_arrival_at",
            field=models.DateTimeField(
                blank=True,
                help_text="Укажите дату и время прибытия курьера для курьерской доставки.",
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="order",
            name="delivery_stage",
            field=models.CharField(
                blank=True,
                choices=[
                    ("", "Не указан"),
                    ("in_transit", "В пути"),
                    ("ready_for_pickup", "На пункте выдачи"),
                ],
                default="",
                max_length=20,
            ),
        ),
    ]
