"""Shared template context for role-aware navigation and header display."""

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP


def user_role_context(request):
    """Expose actual authenticated role flags without inferring from username."""
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or not user.is_active:
        return {
            "user_is_admin": False,
            "user_is_analyst": False,
            "user_role_label": None,
            "can_manage_users": False,
        }

    group_names = set(
        user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).values_list("name", flat=True)
    )
    is_admin = bool(user.is_superuser or ADMIN_GROUP in group_names)
    is_analyst = bool(not is_admin and ANALYST_GROUP in group_names)
    if is_admin:
        role_label = "Admin"
    elif is_analyst:
        role_label = "Analyst"
    else:
        role_label = "Chưa phân quyền"

    return {
        "user_is_admin": is_admin,
        "user_is_analyst": is_analyst,
        "user_role_label": role_label,
        "can_manage_users": is_admin,
    }
