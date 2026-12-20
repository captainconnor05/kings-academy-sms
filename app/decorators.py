from functools import wraps

from flask import abort
from flask_login import current_user


def _capability_required(view, capability):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if not getattr(current_user, capability, False):
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    return _capability_required(view, "is_admin")


def view_all_required(view):
    return _capability_required(view, "can_view_all")


def manage_required(view):
    return _capability_required(view, "can_manage")
