from django.core.management.base import BaseCommand

from apps.orders.services import reconcile_unpaid_orders


class Command(BaseCommand):
    help = "Cancels abandoned unpaid orders and asks Stripe about the other unpaid ones."

    def handle(self, *args, **options):
        counts = reconcile_unpaid_orders()
        self.stdout.write(", ".join(f"{name}: {count}" for name, count in counts.items()))
