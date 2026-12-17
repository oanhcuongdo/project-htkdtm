from datetime import date, datetime, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from market.models import MarketBrief


class UIPolishF811Tests(TestCase):
    def test_base_template_renders_favicon_and_footer(self):
        resp = self.client.get(reverse("overview"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "cafeflow/favicon.svg")
        self.assertContains(resp, "site-footer")
        self.assertContains(resp, "Nhóm 8 – 65HTTT")
        self.assertContains(resp, "https://github.com/DangHuy1302/project-htkdtm/tree/nhom08-65httt")

    def test_brief_detail_formats_vi_numbers_age_and_valid_anchors(self):
        call_command("init_groups")
        user = get_user_model().objects.create_user(username="f811-analyst")
        user.groups.add(Group.objects.get(name="Analyst"))
        self.client.force_login(user)

        snapshot = {
            "period_start": "2026-12-17",
            "period_end": "2026-12-17",
            "as_of": "2026-12-17T10:50:00+00:00",
            "generation": {"mode": "backend"},
            "metrics": [
                {"id": "ico", "label": "Giá ICO", "value": "131.4100", "unit": "US cents/lb"},
                {"id": "ico_change", "label": "Biến động", "value": "0.0304", "unit": "%"},
                {"id": "usd_reference", "label": "Frankfurter", "value": "26065.0000", "unit": "VND/USD"},
            ],
            "findings": [
                {"id": "ico", "kind": "fact", "label": "Giá ICO", "evidence_ids": ["price-380"], "metric_ids": ["ico"]},
            ],
            "notices": [
                {"scope": "Frankfurter", "code": "within_threshold", "age": 38914, "unit": "giây"},
            ],
            "evidence": [
                {
                    "id": "price-380",
                    "kind": "price",
                    "record_id": 380,
                    "source": "ICO",
                    "url": "https://ico.org/documents/I-CIP.pdf",
                    "effective_at": "2026-12-15",
                    "collected_at": "2026-12-16T13:52:39+00:00",
                    "value": "131.4100",
                    "unit": "US cents/lb",
                    "revision": 1,
                }
            ],
        }
        brief = MarketBrief.objects.create(
            period="daily",
            period_start=date(2026, 12, 17),
            period_end=date(2026, 12, 17),
            as_of=datetime(2026, 12, 17, 10, 50, tzinfo=dt_timezone.utc),
            snapshot_hash="a" * 64,
            snapshot=snapshot,
        )
        resp = self.client.get(reverse("brief-detail", args=[brief.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'id="metric-ico"')
        self.assertContains(resp, 'href="#metric-ico"')
        self.assertContains(resp, 'id="price-380"')
        self.assertContains(resp, 'href="#price-380"')
        self.assertContains(resp, "131,4100")
        self.assertContains(resp, "+0,0304")
        self.assertContains(resp, "26.065")
        self.assertContains(resp, "10 giờ 48 phút")
        self.assertContains(resp, "16/12/2026 20:52 (UTC+7)")
