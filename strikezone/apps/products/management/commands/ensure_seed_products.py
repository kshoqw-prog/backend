from django.core.management.base import BaseCommand

from strikezone.apps.products.management.commands.seed_products import PRODUCTS
from strikezone.apps.products.models import Product


class Command(BaseCommand):
    help = "Seed initial product data only when the catalog is empty"

    def handle(self, *args, **kwargs):
        if Product.objects.exists():
            self.stdout.write("Products already exist, skipping initial catalog seed.")
            return

        Product.objects.bulk_create([Product(**product_data) for product_data in PRODUCTS])
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(PRODUCTS)} initial products"))
