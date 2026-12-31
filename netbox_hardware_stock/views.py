from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models import Sum, Q
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_http_methods, require_safe
from dcim.models import Site
from .models import HardwareCategory, HardwarePart, Supplier, StorageLocation, StockTarget, StockLevel, StockMovement
from .forms import CategoryForm, PartForm, SupplierForm, LocationForm, TargetForm, MovementForm
from .services import record_movement
from .rules import stock_status

NS = "plugins:netbox_hardware_stock:"
def admin_only(view):
    from functools import wraps
    @wraps(view)
    def wrapped(request,*args,**kwargs):
        if not request.user.is_authenticated or not request.user.is_superuser:
            raise PermissionDenied
        return view(request,*args,**kwargs)
    return wrapped

@admin_only
@require_safe
def dashboard(request):
    q = request.GET.get("q","").strip()
    site = request.GET.get("site","")
    status = request.GET.get("status","")
    levels = StockLevel.objects.select_related("part","part__category","location","location__site")
    targets = StockTarget.objects.select_related("part","site")
    if q:
        match = Q(part__name__icontains=q)|Q(part__part_number__icontains=q)|Q(part__category__name__icontains=q)
        levels, targets = levels.filter(match), targets.filter(match)
    if site.isdigit():
        levels, targets = levels.filter(location__site_id=site), targets.filter(site_id=site)
    totals = {(x["part_id"],x["location__site_id"]):x["total"]
              for x in levels.values("part_id","location__site_id").annotate(total=Sum("quantity"))}
    rows = []
    for t in targets.order_by("site__name","part__name"):
        qty = totals.get((t.part_id,t.site_id),0)
        rows.append({"target":t,"quantity":qty,"status":stock_status(qty,t.minimum)})
    zero_count = sum(r["quantity"] == 0 for r in rows)
    low_count = sum(r["status"] == "Sotto scorta" for r in rows)
    if status == "zero": rows = [r for r in rows if r["quantity"] == 0]
    elif status == "low": rows = [r for r in rows if r["status"] == "Sotto scorta"]
    elif status == "ok": rows = [r for r in rows if r["status"] == "OK"]
    keys = {(r["target"].part_id,r["target"].site_id) for r in rows}
    return render(request,"netbox_hardware_stock/dashboard.html",{
        "rows":rows,"levels":[l for l in levels.order_by("location__site__name","part__name")
                              if (l.part_id,l.location.site_id) in keys],
        "total":sum(totals.values()),"zero":zero_count,
        "low":low_count,
        "q":q,"current_site":site,"status":status,
        "sites":Site.objects.values_list("id","name").order_by("name")})

CATALOG = {
    "categories": (HardwareCategory,CategoryForm,"Categorie"),
    "parts": (HardwarePart,PartForm,"Catalogo hardware"),
    "suppliers": (Supplier,SupplierForm,"Fornitori"),
    "locations": (StorageLocation,LocationForm,"Ubicazioni"),
    "targets": (StockTarget,TargetForm,"Soglie minime"),
}
@admin_only
@require_safe
def catalog(request,kind):
    if kind not in CATALOG: raise PermissionDenied
    model, _, title = CATALOG[kind]
    return render(request,"netbox_hardware_stock/catalog.html",
        {"objects":model.objects.all(),"kind":kind,"heading":title})

@admin_only
@require_http_methods(["GET","POST"])
def edit(request,kind,pk=None):
    if kind not in CATALOG: raise PermissionDenied
    model, form_class, title = CATALOG[kind]
    instance = get_object_or_404(model,pk=pk) if pk else None
    form = form_class(request.POST if request.method=="POST" else None,instance=instance)
    # A bin with history cannot be moved to another site; use a stock transfer.
    if instance and kind=="locations":
        form.fields["site"].disabled = True
    if instance and kind=="targets":
        form.fields["part"].disabled = True
        form.fields["site"].disabled = True
    if request.method=="POST" and form.is_valid():
        form.save()
        messages.success(request,"Salvato.")
        return redirect(NS+"catalog",kind=kind)
    return render(request,"netbox_hardware_stock/form.html",{"form":form,"heading":title})

@admin_only
@require_http_methods(["GET","POST"])
def movement(request):
    form = MovementForm(request.POST if request.method=="POST" else None)
    if request.method=="POST" and form.is_valid():
        try:
            record_movement(actor=request.user.get_username(), **form.cleaned_data)
        except ValueError as exc:
            form.add_error(None,str(exc))
        else:
            messages.success(request,"Movimento registrato.")
            return redirect(NS+"dashboard")
    return render(request,"netbox_hardware_stock/form.html",{"form":form,"heading":"Nuovo movimento"})

@admin_only
@require_safe
def history(request):
    from django.core.paginator import Paginator
    items = StockMovement.objects.select_related("part","source","destination","supplier","device")
    page = Paginator(items,100).get_page(request.GET.get("page"))
    return render(request,"netbox_hardware_stock/history.html",{"page":page})
