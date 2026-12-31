"""Permission-aware HTML views and CSV export for Hardware Stock."""

import csv
from collections import defaultdict

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q, Sum
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_safe
from .access import allowed, permitted, require
from .alerts import refresh_alert
from .forms import (IdentifyForm, LocationForm, MovementForm, PartForm, StockFilter,
                    SupplierForm, TargetForm, TransitionForm)
from .lots import available_lots
from .models import HardwareAsset, HardwarePart, StorageLocation, StockLevel, StockMovement, StockTarget, Supplier
from .photos import photo_slots
from .rules import stock_status
from .services import identify_unit, record_movement, transition

NS = "plugins:netbox_hardware_stock:"
TPL = "netbox_hardware_stock/"
CATALOG = {
    "parts": (HardwarePart, PartForm, "Hardware Catalog"),
    "suppliers": (Supplier, SupplierForm, "Suppliers"),
    "locations": (StorageLocation, LocationForm, "Storage Locations"),
    "targets": (StockTarget, TargetForm, "Stock Thresholds"),
}


def page(request, qs):
    return Paginator(qs, 100).get_page(request.GET.get("page"))


def submit(form, operation):
    """Catch validation errors outside the atomic block so all writes roll back."""
    try:
        with transaction.atomic():
            return operation()
    except (ValueError, ValidationError, IntegrityError) as exc:
        if isinstance(exc, IntegrityError):
            text = "Conflicting data. Check stock, serial, asset tag and slot availability."
        else:
            text = " ".join(exc.messages) if isinstance(exc, ValidationError) else str(exc)
        form.add_error(None, text)


def export(rows):
    """Quote formula-like values before spreadsheets interpret catalog text."""
    response = HttpResponse(content_type="text/csv", headers={"Content-Disposition": 'attachment; filename="reorder.csv"'})
    writer = csv.writer(response)
    writer.writerow(["Site", "Part", "Manufacturer", "Part number", "Available", "Minimum", "Order"])
    for row in rows:
        t = row["target"]
        fields = [str(x or "") for x in (t.site, t.part, t.part.manufacturer, t.part.part_number)]
        writer.writerow([("'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v) for v in fields]
                        + [row["quantity"], t.minimum, row["order"]])
    return response


@permitted("view_stocklevel", "view_stocktarget", "view_hardwarepart")
@require_safe
def dashboard(request, mode="dashboard"):
    """Build both stock views from the same authorized balances.

    Filtered lot counts drive the visible quantity. The full site balance drives
    threshold status and purchasing so selecting one serial cannot cause a reorder.
    """
    user = request.user
    filters = StockFilter(request.GET, user=user)
    parts = allowed(HardwarePart.objects.all(), user)
    targets = allowed(StockTarget.objects.all(), user).filter(part__in=parts).select_related(
        "part__manufacturer", "part__module_type", "site")
    targets = targets.prefetch_related(photo_slots("part__photos"))
    if not filters.is_valid():
        targets = targets.none()
    f = filters.cleaned_data
    for field in ("name", "part_number"):
        if f.get(field):
            targets = targets.filter(**{f"part__{field}__icontains": f[field]})
    for field in ("manufacturer", "category"):
        if f.get(field):
            targets = targets.filter(**{f"part__{field}": f[field]})
    if f.get("site"):
        targets = targets.filter(site=f["site"])
    targets = list(targets.order_by("part__name", "site__name"))
    part_ids = {t.part_id for t in targets}
    levels = allowed(StockLevel.objects.filter(part_id__in=part_ids), user).select_related(
        "location__site", "location__location")
    totals, details = defaultdict(int), defaultdict(list)
    lookup = {}
    for level in levels:
        totals[level.part_id, level.location.site_id] += level.quantity
        lookup[level.part_id, level.location_id] = level
    suppliers = allowed(Supplier.objects.all(), user).in_bulk()
    assets = allowed(HardwareAsset.objects.filter(part_id__in=part_ids, state="stock"), user)
    if f.get("serial"):
        assets = assets.filter(serial_number__icontains=f["serial"])
    for asset in assets:
        level = lookup.get((asset.part_id, asset.location_id))
        if level and (not f.get("supplier") or asset.supplier_id == f["supplier"].pk):
            details[asset.part_id, asset.site_id].append(dict(level=level, asset=asset,
                supplier=suppliers.get(asset.supplier_id), quantity=1))
    if not f.get("serial") and (mode in ("stock", "dashboard") or f.get("supplier")):
        # Reconstruct FIFO provenance from the complete history of these parts.
        # Applying a supplier filter before replay would lose transfers and issues.
        ledger = defaultdict(list)
        for move in StockMovement.objects.filter(part_id__in=part_ids).order_by("pk").only(
                "part_id", "source_id", "destination_id", "quantity", "asset_id", "kind", "supplier_id").iterator():
            ledger[move.part_id].append(move)
        for part_id, moves in ledger.items():
            for (location, supplier), qty in available_lots(moves).items():
                level = lookup.get((part_id, location))
                if level and (not f.get("supplier") or supplier == f["supplier"].pk):
                    details[part_id, level.location.site_id].append(dict(level=level, quantity=qty,
                        supplier=suppliers.get(supplier), can_identify=not supplier or supplier in suppliers))
    rows = []
    statuses = {"zero": "Out of Stock", "low": "Low Stock", "ok": "Available"}
    for t in targets:
        key = t.part_id, t.site_id
        count = totals[key]
        status = stock_status(count, t.minimum)
        if f.get("status") and status != statuses[f["status"]]:
            continue
        if mode in ("low", "export") and status == "Available":
            continue
        quantity = count
        if f.get("supplier") or f.get("serial"):
            if not details[key]:
                continue
            if mode not in ("low", "export"):
                quantity = sum(x["quantity"] for x in details[key])
        rows.append(dict(target=t, quantity=quantity, lots=details[key], status=status,
                         order=max(0, t.minimum - count)))
    if mode == "export":
        return export(rows)
    return render(request, TPL + "dashboard.html", {
        "filters": filters, "rows": rows, "mode": mode,
        "total": sum(r["quantity"] for r in rows),
        "zero": sum(r["status"] == "Out of Stock" for r in rows),
        "low": sum(r["status"] == "Low Stock" for r in rows),
        "alerts": sum(bool(r["target"].alert_since) for r in rows),
    })


@permitted()
@require_safe
def catalog(request, kind):
    if kind not in CATALOG:
        raise Http404
    model, _, title = CATALOG[kind]
    require(request.user, "view_" + model._meta.model_name)
    objects = allowed(model.objects.all(), request.user)
    q = request.GET.get("q", "").strip()
    if kind == "targets":
        objects = objects.select_related("part", "site").order_by("site__name", "part__name")
        objects = objects.filter(part__name__icontains=q)
    elif kind == "parts":
        objects = objects.select_related("manufacturer", "module_type").prefetch_related(photo_slots()).filter(
            Q(name__icontains=q) | Q(category__icontains=q) | Q(part_number__icontains=q))
    else:
        objects = objects.filter(name__icontains=q)
        if kind == "locations":
            objects = objects.select_related("site", "location")
        elif kind == "suppliers":
            receipts = Q(stockmovement__in=allowed(StockMovement.objects.filter(kind="receive"), request.user))
            objects = objects.annotate(receipts=Count("stockmovement", filter=receipts),
                units=Sum("stockmovement__quantity", filter=receipts, default=0)).order_by("name")
    return render(request, TPL + "catalog.html", {"page": page(request, objects), "kind": kind, "heading": title})


@permitted()
@require_http_methods(["GET", "POST"])
def edit(request, kind, pk=None):
    if kind not in CATALOG:
        raise Http404
    model, form_class, title = CATALOG[kind]
    action = ("change_" if pk else "add_") + model._meta.model_name
    require(request.user, action)
    instance = get_object_or_404(allowed(model.objects.all(), request.user, "change"), pk=pk) if pk else None
    form = form_class(request.POST if request.method == "POST" else None, files=request.FILES, instance=instance, user=request.user)
    if instance and kind in ("locations", "targets"):
        form.fields["site"].disabled = True
    if instance and kind == "targets":
        form.fields["part"].disabled = True

    def save():
        if kind == "targets":
            HardwarePart.objects.select_for_update().get(pk=form.instance.part_id)
        obj = form.save()
        require(request.user, action, obj)
        if kind == "parts":
            form.save_photos()
        if kind == "targets":
            refresh_alert(obj.part, obj.site)
        return obj

    if request.method == "POST" and form.is_valid() and submit(form, save):
        return redirect(NS + kind)
    return render(request, TPL + "form.html", {"form": form, "heading": title})


@permitted("add_stockmovement")
@require_http_methods(["GET", "POST"])
def movement(request):
    initial = {"quantity": 1}
    if request.GET.get("supplier", "").isdecimal():
        initial.update(supplier=get_object_or_404(allowed(Supplier.objects.all(), request.user),
            pk=request.GET["supplier"]), kind="receive")
    form = MovementForm(request.POST if request.method == "POST" else None, user=request.user, initial=initial)

    def save():
        m = record_movement(actor=request.user.get_username(), **form.cleaned_data)
        require(request.user, "add_stockmovement", m)
        if m.asset_id:
            require(request.user, "add_hardwareasset", m.asset)
        return m

    if request.method == "POST" and form.is_valid():
        result = submit(form, save)
        if result:
            return redirect(NS + "asset", uid=result.asset.uid) if result.asset_id else redirect(NS + "dashboard")
    return render(request, TPL + "form.html", {"form": form, "heading": "New movement"})


@permitted("add_hardwareasset", "add_stockmovement", "view_stocklevel")
@require_http_methods(["GET", "POST"])
def identify(request, pk, supplier_id):
    level = get_object_or_404(allowed(StockLevel.objects.all(), request.user), pk=pk)
    supplier = get_object_or_404(allowed(Supplier.objects.all(), request.user), pk=supplier_id) if supplier_id else None
    form = IdentifyForm(request.POST if request.method == "POST" else None, user=request.user)

    def save():
        asset = identify_unit(actor=request.user.get_username(), level=level, supplier=supplier, **form.cleaned_data)
        require(request.user, "add_hardwareasset", asset)
        require(request.user, "add_stockmovement", asset.stockmovement_set.get())
        return asset

    if request.method == "POST" and form.is_valid():
        asset = submit(form, save)
        if asset:
            return redirect(NS + "asset", uid=asset.uid)
    return render(request, TPL + "form.html", {"form": form,
        "heading": f"Track one unit · {level.part} · {level.location} · {supplier or 'Unknown supplier'}"})


@permitted("view_hardwareasset")
@require_safe
def assets(request):
    q = request.GET.get("q", "").strip()
    items = allowed(HardwareAsset.objects.all(), request.user).filter(
        Q(part__name__icontains=q) | Q(serial_number__icontains=q) | Q(asset_tag__icontains=q)
        | Q(part__part_number__icontains=q) | Q(order_reference__icontains=q) | Q(uid__icontains=q))
    if request.GET.get("state"):
        items = items.filter(state=request.GET["state"])
    items = items.select_related("part__manufacturer", "site", "location", "device").order_by("part__name", "pk")
    return render(request, TPL + "assets.html", {"page": page(request, items), "states": HardwareAsset.State.choices})


def movements(user):
    return allowed(StockMovement.objects.all(), user).select_related(
        "asset", "part__manufacturer", "source__site", "destination__site", "supplier", "device")


@permitted("view_hardwareasset")
@require_http_methods(["GET", "POST"])
def asset_detail(request, uid):
    asset = get_object_or_404(allowed(HardwareAsset.objects.all(), request.user).prefetch_related(photo_slots("part__photos")), uid=uid)
    form = None
    if request.method == "POST" or (asset.state != "retired" and request.user.has_perm(
            "netbox_hardware_stock.change_hardwareasset", asset) and request.user.has_perm("netbox_hardware_stock.add_stockmovement")):
        require(request.user, "change_hardwareasset", asset)
        form = TransitionForm(request.POST if request.method == "POST" else None, asset=asset, user=request.user)
        if request.method == "POST" and form.is_valid() and submit(form,
                lambda: transition(user=request.user, asset=asset, **form.cleaned_data)):
            messages.success(request, "Asset updated.")
            return redirect(NS + "asset", uid=uid)
    return render(request, TPL + "asset.html", {"asset": asset, "form": form,
        "page": page(request, movements(request.user).filter(asset=asset))})


@permitted("view_stockmovement")
@require_safe
def history(request, pk=None):
    q = request.GET.get("q", "").strip()
    items = movements(request.user)
    supplier = None
    if pk:
        supplier = get_object_or_404(allowed(Supplier.objects.all(), request.user), pk=pk)
        items = items.filter(supplier=supplier, kind="receive")
    if q:
        items = items.filter(Q(part__name__icontains=q) | Q(part__part_number__icontains=q)
            | Q(part__manufacturer__name__icontains=q) | Q(part__category__icontains=q)
            | Q(reference__icontains=q) | Q(ticket__icontains=q) | Q(serial_number__icontains=q))
    return render(request, TPL + "history.html", {"supplier": supplier, "page": page(request, items),
        "units": items.aggregate(total=Sum("quantity", default=0))["total"]})


purchases = history


@permitted("view_hardwarepart")
@require_safe
def photo(request, pk, slot):
    """Authorize the parent on every request, even for a direct thumbnail URL."""
    part = get_object_or_404(HardwarePart, pk=pk)
    require(request.user, "view_hardwarepart", part)
    field = "thumbnail" if request.GET.get("thumb") == "1" else "image"
    picture = get_object_or_404(part.photos.only(field), slot=slot)
    response = HttpResponse(bytes(getattr(picture, field)), content_type="image/jpeg")
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    return response
