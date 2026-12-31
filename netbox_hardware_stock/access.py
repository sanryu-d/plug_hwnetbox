"""Use Django permissions with NetBox's object-aware authentication backend."""
from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

APP = "netbox_hardware_stock."


def require(user, action, obj=None):
    if not user.has_perm(APP + action, obj):
        raise PermissionDenied


def allowed(queryset, user, action="view"):
    """Prefer NetBox-scoped querysets and fall back to per-object permission checks."""
    if user.is_superuser:
        return queryset
    if hasattr(queryset, "restrict"):
        return queryset.restrict(user, action)
    meta = queryset.model._meta
    permission = f"{meta.app_label}.{action}_{meta.model_name}"
    if not user.has_perm(permission):
        return queryset.none()
    return queryset.filter(pk__in=[obj.pk for obj in queryset if user.has_perm(permission, obj)])


def permitted(*actions):
    def decorate(view):
        @login_required
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            for action in actions:
                require(request.user, action)
            return view(request, *args, **kwargs)
        return wrapper
    return decorate
