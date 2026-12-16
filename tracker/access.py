from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods


def access(scope="all", methods=("GET",)):
    def decorate(view):
        @login_required
        @require_http_methods(methods)
        @wraps(view)
        def guarded(request, *args, **kwargs):
            u = request.user
            if not (
                u.administrator
                or (scope != "admin" and u.manager)
                or (scope == "all" and u.role == "ward" and u.department_id)
            ):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return guarded

    return decorate


def page(request, title, template="table.html", **context):
    return render(request, template, dict(title=title, **context))


def done(request, url, message="Changes saved."):
    messages.success(request, message)
    return redirect(url)


def csrf_error(request, reason=""):
    return render(request, "403.html", status=403)


def paginate(request, queryset):
    """Keep the search and filter values when following a page link."""
    from django.core.paginator import Paginator

    records = Paginator(queryset, 40).get_page(request.GET.get("page"))
    filters = request.GET.copy()
    filters.pop("page", None)
    return {"records": records, "filters_query": filters.urlencode()}
