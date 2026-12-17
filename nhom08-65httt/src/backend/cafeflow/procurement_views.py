from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlsplit

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from accounts.roles import ADMIN_GROUP, ANALYST_GROUP
from cafeflow.price_conversion import PriceConversionError
from cafeflow.procurement_cost import ProcurementCostError
from cafeflow.procurement_forms import ProcurementForm
from cafeflow.procurement_inputs import ProcurementInputError, SelectionMode, prepare_procurement_inputs
from market.models import CollectionRun, ExchangeRateObservation


ERROR_MESSAGES = {
    "price_not_found": "Không tìm thấy giá phù hợp. Kiểm tra chuỗi, ID và thời điểm tham chiếu.",
    "price_not_current": "Quan sát giá đã được thay thế. Hãy chọn bản hiện hành.",
    "price_invalid": "Quan sát giá không đủ điều kiện để tính.",
    "price_series_mismatch": "ID giá không thuộc chuỗi đã chọn.",
    "price_after_reference": "Ngày hiệu lực của giá sau ngày tham chiếu.",
    "fx_required": "Chọn loại tỷ giá hoặc nhập ID quan sát tỷ giá.",
    "invalid_simulated_fx": "Tỷ giá giả định [MO PHONG] phải là số dương.",
    "fx_not_found": "Không có tỷ giá phù hợp trước hoặc tại mốc chọn FX.",
    "fx_not_current": "Quan sát tỷ giá đã được thay thế. Hãy chọn bản hiện hành.",
    "fx_invalid": "Quan sát tỷ giá không đủ điều kiện để tính.",
    "fx_pair_mismatch": "Chọn tỷ giá USD/VND do Vietcombank công bố.",
    "fx_rate_type_mismatch": "ID tỷ giá không khớp với loại đã chọn.",
    "fx_after_reference": "Tỷ giá có hiệu lực sau mốc được phép cho chế độ đã chọn.",
    "unsupported_unit": "Đơn vị của giá chưa được hỗ trợ.",
    "unsupported_currency": "Tiền tệ của giá không phù hợp với đơn vị.",
    "unsupported_price_type": "Loại giá không phù hợp với đơn vị.",
    "missing_exchange_rate": "Cần tỷ giá hợp lệ cho giá USD.",
    "invalid_exchange_rate": "Tỷ giá phải là số hữu hạn lớn hơn 0.",
    "invalid_price": "Giá gốc phải là số hữu hạn lớn hơn 0.",
    "invalid_reference_price": "Giá tham chiếu phải lớn hơn 0.",
    "invalid_quantity_kg": "Khối lượng phải lớn hơn 0.",
    "invalid_budget_vnd": "Ngân sách phải lớn hơn 0.",
    "fractional_budget_vnd": "Ngân sách phải là số đồng nguyên.",
    "calculation_out_of_range": "Chi phí vượt phạm vi tính toán.",
    "conversion_out_of_range": "Giá quy đổi vượt phạm vi tính toán.",
    "invalid_reference_at": "Thời điểm tham chiếu không hợp lệ.",
}


def _display_duration(duration):
    hours, minutes = divmod(duration // timedelta(minutes=1), 60)
    if hours:
        return f"{hours} giờ {minutes} phút"
    return f"{minutes} phút" if minutes else "Dưới 1 phút"


def _public_url(url):
    try:
        URLValidator(schemes=["http", "https"])(url)
        if urlsplit(url).username is None:
            return url
    except (ValidationError, ValueError):
        return ""
    return ""


def _format_amount(value, places=0, *, trim=False):
    whole, separator, fraction = f"{value:,.{places}f}".partition(".")
    if trim:
        fraction = fraction.rstrip("0")
    whole = whole.replace(",", ".")
    return f"{whole},{fraction}" if separator and fraction else whole


@never_cache
@login_required(login_url="procurement-login")
@require_http_methods(["GET", "POST"])
def procurement_page(request):
    user = request.user
    if not user.is_active or not (user.is_superuser or user.groups.filter(name__in=(ADMIN_GROUP, ANALYST_GROUP)).exists()):
        return render(request, "cafeflow/procurement_access.html", status=403)

    form = ProcurementForm(request.POST if request.method == "POST" else None)
    context = {"form": form}
    if request.method == "POST" and form.is_valid():
        values = form.cleaned_data
        try:
            result = prepare_procurement_inputs(
                selection_mode=values["selection_mode"], reference_at=values["reference_at"],
                price_series_id=values["price_series_id"].pk, price_observation_id=values["price_observation_id"],
                fx_rate_type=values["fx_rate_type"] or None, fx_observation_id=values["fx_observation_id"],
                simulated_fx_vnd=values.get("simulated_fx_vnd"),
                quantity_kg=values["quantity_kg"], budget_vnd=values["budget_vnd"],
            )
        except (ProcurementInputError, ProcurementCostError, PriceConversionError) as error:
            message = ERROR_MESSAGES.get(error.code, "Kiểm tra lại dữ liệu đã chọn.")
            if error.code == "fx_not_found" and values["selection_mode"] == SelectionMode.HISTORICAL_REFERENCE:
                message = "Không có tỷ giá phù hợp với mốc lịch sử. Hãy kiểm tra loại, ID hoặc ngày tham chiếu."
            field = getattr(error, "field", None)
            form.add_error(field if field in form.fields else None, message)
        else:
            cost = result.cost
            context.update(
                result=result,
                price_url=_public_url(result.price.trace.source_url),
                amounts={
                    "original": _format_amount(result.price.value, 4),
                    "converted": _format_amount(cost.reference_price_vnd_per_kg, 4),
                    "quantity": _format_amount(cost.quantity_kg, 4, trim=True),
                    "budget": _format_amount(cost.budget_vnd),
                    "total": _format_amount(cost.reference_cost_vnd),
                    "delta": _format_amount(cost.budget_delta_vnd),
                    "percentage": _format_amount(cost.budget_delta_pct, 2),
                },
            )
            if result.fx:
                if result.fx.rate_type == "simulated":
                    fx_rate_label = "Tỷ giá giả định [MO PHONG]"
                elif result.fx.rate_type == ExchangeRateObservation.RateType.REFERENCE:
                    fx_rate_label = "Tham chiếu tổng hợp (Frankfurter)"
                else:
                    fx_rate_label = ExchangeRateObservation.RateType(result.fx.rate_type).label
                context.update(
                    fx_url=_public_url(result.fx.trace.source_url),
                    fx_rate_label=fx_rate_label,
                    fx_age_text=_display_duration(result.fx_age_at_reference),
                    fx_selection_age_text=_display_duration(result.fx_freshness.age),
                    fx_amount=_format_amount(result.fx.value, 4, trim=True),
                )
    if "result" not in context:
        context["has_prices"] = form.fields["price_series_id"].queryset.exists()
        context["has_fx"] = ExchangeRateObservation.objects.filter(
            source__code="vietcombank", currency_code="USD", is_current=True,
            rate_type__in=ExchangeRateObservation.RateType.values,
            value__gt=0, value__lt=Decimal("10000000000"),
            run__status=CollectionRun.Status.SUCCEEDED, run__source__code="vietcombank",
        ).exists()
    return render(request, "cafeflow/procurement.html", context)
