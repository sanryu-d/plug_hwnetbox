from django.urls import path
from . import views
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("catalog/<str:kind>/", views.catalog, name="catalog"),
    path("catalog/<str:kind>/add/", views.edit, name="add"),
    path("catalog/<str:kind>/<int:pk>/edit/", views.edit, name="edit"),
    path("movement/", views.movement, name="movement"),
    path("history/", views.history, name="history"),
]
