"""Edge-triggered, per-site threshold alerts with optional post-commit delivery."""

from functools import partial

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from .models import StockLevel, StockTarget


def refresh_alert(part, site):
    """Latch once per shortage. Clear only when recovered or explicitly disabled.

    Mail is scheduled on commit: a failed installation cannot emit an alert.
    """
    target, _ = StockTarget.objects.select_for_update().get_or_create(part=part, site=site)
    count = StockLevel.objects.filter(part=part, location__site=site).aggregate(n=Sum("quantity", default=0))["n"]
    active = target.notify and (not count or count < target.minimum)
    if bool(target.alert_since) == active:
        return
    target.alert_since = timezone.now() if active else None
    target.save(update_fields=["alert_since"])
    recipients = settings.PLUGINS_CONFIG.get("netbox_hardware_stock", {}).get("alert_recipients", [])
    if active and recipients:
        transaction.on_commit(partial(send_mail, "Hardware stock below minimum",
            f"{part} at {site}: {count} available, minimum {target.minimum}.",
            settings.DEFAULT_FROM_EMAIL, recipients), robust=True)
