from django.urls import reverse_lazy
from wagtail import hooks
from wagtail.admin.menu import MenuItem


@hooks.register("register_admin_menu_item")
def register_cafeflow_portal_menu_item():
    """Add a direct return link from Wagtail Admin back to CafeFlow Market BI."""
    return MenuItem(
        "Quay lại CafeFlow BI",
        reverse_lazy("overview"),
        icon_name="home",
        order=9000,
    )
