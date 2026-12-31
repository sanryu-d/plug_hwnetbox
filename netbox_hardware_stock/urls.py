"""Stable named routes for the warehouse UI, including legacy catalog paths."""

from django.urls import path
from . import views

urlpatterns = [
    path("parts/<int:pk>/photos/<int:slot>/", views.photo, name="photo"),
    path("", views.dashboard, name="dashboard"),
    path("stock/", views.dashboard, {"mode": "stock"}, name="stock"),
    path("low-stock/", views.dashboard, {"mode": "low"}, name="low"),
    path("low-stock/export/", views.dashboard, {"mode": "export"}, name="export"),
    path("assets/", views.assets, name="assets"),
    path("assets/<uuid:uid>/", views.asset_detail, name="asset"),
    path("identify/<int:pk>/<int:supplier_id>/", views.identify, name="identify"),
    path("suppliers/<int:pk>/", views.purchases, name="purchases"),
    *[path(f"catalog/{kind}/", views.catalog, {"kind": kind}, name=kind) for kind in views.CATALOG],
    path("catalog/<str:kind>/", views.catalog, name="catalog"),
    path("catalog/<str:kind>/add/", views.edit, name="add"),
    path("catalog/<str:kind>/<int:pk>/edit/", views.edit, name="edit"),
    path("movement/", views.movement, name="movement"),
    path("history/", views.history, name="history"),
]
