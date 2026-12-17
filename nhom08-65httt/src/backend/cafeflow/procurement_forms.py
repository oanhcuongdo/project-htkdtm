import re
from datetime import timedelta, timezone as fixed_timezone
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Exists, OuterRef
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from cafeflow.procurement_inputs import SelectionMode
from market.models import CollectionRun, ExchangeRateObservation, PriceObservation, PriceSeries
from procurement.models import PurchasePlan
from crm_integration.client import CiviCRMError, get_organization, integration_enabled


VIETNAM_TIME = fixed_timezone(timedelta(hours=7))
DATE_TIME_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}")
NATIVE_DATE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,3})?)?")


def parse_reference(value):
    if len(value) > 40 or not DATE_TIME_PREFIX.match(value):
        return None
    try:
        return parse_datetime(value)
    except (ValueError, OverflowError):
        return None


class HistoricalTimeInput(forms.TextInput):
    input_type = "datetime-local"

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        if value:
            parsed = parse_reference(value)
            # Native date inputs silently clear values that cannot be rendered.
            if parsed is None or not NATIVE_DATE_TIME.fullmatch(value):
                context["widget"]["type"] = "text"
        return context


class PriceSeriesChoice(forms.ModelChoiceField):
    def label_from_instance(self, series):
        return f"{series.name} · {series.source.name}"


def observation_id(label, help_text):
    return forms.IntegerField(
        label=label, help_text=help_text, required=False, min_value=1, max_value=2**63 - 1,
    )


class ProcurementForm(forms.Form):
    selection_mode = forms.ChoiceField(
        label="Chế độ",
        choices=[
            ("", "Chọn chế độ"),
            (SelectionMode.CURRENT_PLANNING, "Lập kế hoạch hiện tại"),
            (SelectionMode.HISTORICAL_REFERENCE, "Tham chiếu lịch sử"),
        ],
        widget=forms.Select(attrs={"aria-describedby": "procurement-mode-help"}),
    )
    price_series_id = PriceSeriesChoice(label="Chuỗi giá ICO", queryset=PriceSeries.objects.none(),
                                       empty_label="Chọn chuỗi giá")
    price_observation_id = observation_id(
        "ID quan sát giá", "Để trống để chọn giá hợp lệ gần nhất trong chuỗi theo mốc tham chiếu.",
    )
    fx_rate_type = forms.ChoiceField(
        label="Loại tỷ giá USD", required=False,
        choices=[("", "Chọn loại tỷ giá"), *ExchangeRateObservation.RateType.choices],
        help_text="Chọn Tham chiếu (Frankfurter) hoặc Mua/Bán (Vietcombank), hoặc nhập tỷ giá giả định bên dưới.",
    )
    fx_observation_id = observation_id(
        "ID quan sát tỷ giá", "Nếu nhập cả loại và ID, hai lựa chọn phải khớp.",
    )
    simulated_fx_vnd = forms.DecimalField(
        label="Tỷ giá giả định [MO PHONG] (VND/USD)", required=False, min_value=Decimal("1"),
        max_digits=14, decimal_places=4,
        widget=forms.NumberInput(attrs={"inputmode": "decimal", "placeholder": "Ví dụ: 25400"}),
        help_text="Chỉ dùng cho kịch bản mô phỏng khi chưa có tỷ giá Vietcombank; để trống nếu chọn loại hoặc ID tỷ giá.",
    )
    quantity_kg = forms.DecimalField(label="Khối lượng (kg)", min_value=Decimal("0.0001"),
                                     max_digits=14, decimal_places=4,
                                     widget=forms.NumberInput(attrs={"inputmode": "decimal"}))
    budget_vnd = forms.DecimalField(label="Ngân sách (VND)", min_value=Decimal("1"),
                                     max_digits=18, decimal_places=0,
                                     widget=forms.NumberInput(attrs={"inputmode": "numeric"}))
    reference_at = forms.CharField(
        label="Thời điểm tham chiếu lịch sử", required=False,
        widget=HistoricalTimeInput(attrs={"step": "any", "maxlength": 40}),
        help_text="Chỉ dùng cho chế độ lịch sử. Chọn ngày giờ Việt Nam (UTC+7), ví dụ 26/11/2026 lúc 16:00.",
    )

    def __init__(self, *args, commodity=None, **kwargs):
        super().__init__(*args, **kwargs)
        prices = PriceObservation.objects.filter(
            series_id=OuterRef("pk"), is_current=True, value__gt=0, value__lt=Decimal("10000000000"),
            run__status=CollectionRun.Status.SUCCEEDED, run__source_id=OuterRef("source_id"),
        )
        series = PriceSeries.objects.filter(Exists(prices)).select_related("source").order_by("name", "pk")
        if commodity is None:
            series = series.filter(
                source__code="ico", currency="USD", unit="usd_cent_per_lb",
                price_type=PriceSeries.PriceType.INDICATOR,
            )
        else:
            series = series.filter(commodity__iexact=commodity)
            self.fields["price_series_id"].label = "Chuỗi giá của hàng hóa"
        self.fields["price_series_id"].queryset = series

    def clean(self):
        values = super().clean()
        mode = values.get("selection_mode")
        if mode == SelectionMode.CURRENT_PLANNING:
            values["reference_at"] = timezone.now()
        elif mode == SelectionMode.HISTORICAL_REFERENCE and "reference_at" in values:
            raw_reference = values["reference_at"]
            reference = parse_reference(raw_reference)
            if reference is None:
                message = (
                    "Chọn ngày và giờ tham chiếu." if not raw_reference
                    else "Ngày giờ không hợp lệ. Nhập theo giờ Việt Nam, ví dụ 2026-11-26T16:00."
                )
                self.add_error("reference_at", message)
                return values
            if timezone.is_naive(reference):
                reference = timezone.make_aware(reference, VIETNAM_TIME)
            if reference > timezone.now():
                self.add_error("reference_at", "Thời điểm tham chiếu lịch sử phải ở hiện tại hoặc quá khứ.")
            else:
                values["reference_at"] = reference
        return values

    @property
    def has_advanced_values(self):
        return any(self[name].value() or self[name].errors for name in ("price_observation_id", "fx_observation_id"))


class PurchasePlanForm(forms.ModelForm):
    quantity_kg = forms.DecimalField(
        label="Khối lượng (kg)", min_value=Decimal("0.001"), max_digits=18, decimal_places=3,
        widget=forms.NumberInput(attrs={"inputmode": "decimal"}),
    )
    budget_vnd = forms.DecimalField(
        label="Ngân sách (VND)", min_value=Decimal("1"), max_digits=18, decimal_places=0,
        widget=forms.NumberInput(attrs={"inputmode": "numeric"}),
    )

    class Meta:
        model = PurchasePlan
        fields = ("name", "commodity", "planned_for", "quantity_kg", "budget_vnd")
        labels = {"name": "Tên kế hoạch", "commodity": "Mã hàng hóa", "planned_for": "Ngày dự kiến"}
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Ví dụ: Thu mua Robusta quý I/2027"}),
            "commodity": forms.TextInput(attrs={"list": "commodity-options", "placeholder": "Ví dụ: robustas"}),
            "planned_for": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }
        help_texts = {
            "commodity": "Chọn hoặc nhập mã hàng hóa khớp chuỗi giá hiện có (ví dụ: robustas).",
            "quantity_kg": "Nhập khối lượng tính bằng kg (ví dụ: 1000).",
            "budget_vnd": "Nhập ngân sách tối đa bằng VND (ví dụ: 80000000).",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.commodity_choices = tuple(
            PriceSeries.objects.order_by("commodity").values_list("commodity", flat=True).distinct()
        )
        self.civicrm_enabled = integration_enabled()
        self.civicrm_selected_name = ""
        if self.civicrm_enabled:
            self.fields["civicrm_organization_id"] = forms.IntegerField(
                required=False,
                min_value=1,
                max_value=2**63 - 1,
                widget=forms.HiddenInput(),
            )
            organization = getattr(self.instance, "civicrm_organization", None)
            if organization:
                self.initial["civicrm_organization_id"] = organization.civicrm_contact_id
                self.civicrm_selected_name = organization.display_name

    def clean_civicrm_organization_id(self):
        contact_id = self.cleaned_data.get("civicrm_organization_id")
        if contact_id is None:
            return None
        current = getattr(self.instance, "civicrm_organization", None)
        if current and current.civicrm_contact_id == contact_id:
            self.civicrm_selected_name = current.display_name
            return {
                "id": current.civicrm_contact_id,
                "display_name": current.display_name,
                "contact_type": "Organization",
                "is_deleted": False,
            }
        try:
            contact = get_organization(contact_id)
        except CiviCRMError as error:
            raise ValidationError("Không thể xác minh tổ chức trong CiviCRM. Hãy tìm và chọn lại.") from error
        self.civicrm_selected_name = contact["display_name"]
        return contact


class PurchasePlanEditForm(PurchasePlanForm):
    expected_plan_version = forms.IntegerField(min_value=1, max_value=2**63 - 1, widget=forms.HiddenInput())


class SavedScenarioForm(ProcurementForm):
    quantity_kg = None
    budget_vnd = None
    expected_plan_version = forms.IntegerField(min_value=1, max_value=2**63 - 1, widget=forms.HiddenInput())

    def selectors(self):
        values = self.cleaned_data
        return {
            "selection_mode": values["selection_mode"],
            "reference_at": values["reference_at"],
            "price_series_id": values["price_series_id"].pk,
            "price_observation_id": values["price_observation_id"],
            "fx_rate_type": values["fx_rate_type"] or None,
            "fx_observation_id": values["fx_observation_id"],
            "simulated_fx_vnd": values.get("simulated_fx_vnd"),
        }
