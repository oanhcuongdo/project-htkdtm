
from django.contrib.auth.views import LoginView
from django.urls import include, path, reverse_lazy
from wagtail.admin import urls as wagtailadmin_urls

from cafeflow import procurement_plan_views as plans
from cafeflow.bi_navigation import bi_home
from cafeflow.brief_views import BriefDetailAPI, BriefListAPI, brief_detail, brief_list
from cafeflow.news_api import NewsDetail, NewsList
from cafeflow.procurement_views import procurement_page
from cafeflow.views import news_detail, news_list, overview
from market.internal_views import InternalIcoCollectView
from market.views import ExchangeRateList, PriceList, exchange_rate_page, price_page

urlpatterns = [
    path("", overview, name="overview"),
    path("bi/", bi_home, name="bi-home"),
    path(
        "bi/login/",
        LoginView.as_view(template_name="cafeflow/bi_home.html", next_page=reverse_lazy("bi-home")),
        name="bi-login",
    ),
    path("news/", news_list, name="news-list"),
    path(
        "news/login/",
        LoginView.as_view(template_name="cafeflow/news_access.html", next_page=reverse_lazy("news-list")),
        name="news-login",
    ),
    path("news/<int:news_id>/", news_detail, name="news-detail"),
    path("briefs/", brief_list, name="brief-list"),
    path("briefs/login/", LoginView.as_view(template_name="cafeflow/brief_access.html",
                                            next_page=reverse_lazy("brief-list")), name="brief-login"),
    path("briefs/<int:pk>/", brief_detail, name="brief-detail"),
    path("procurement/", procurement_page, name="procurement-page"),
    path("procurement/plans/", plans.plan_list, name="procurement-plan-list"),
    path("procurement/plans/new/", plans.plan_create, name="procurement-plan-create"),
    path("procurement/plans/<int:pk>/", plans.plan_detail, name="procurement-plan-detail"),
    path("procurement/plans/<int:pk>/edit/", plans.plan_edit, name="procurement-plan-edit"),
    path("procurement/plans/<int:pk>/scenarios/new/", plans.scenario_create, name="procurement-scenario-create"),
    path("procurement/plans/<int:pk>/scenarios/<int:snapshot_id>/", plans.snapshot_detail,
         name="procurement-snapshot-detail"),
    path(
        "procurement/login/",
        LoginView.as_view(template_name="cafeflow/procurement_access.html", next_page=reverse_lazy("procurement-page")),
        name="procurement-login",
    ),
    path("market/", price_page, name="price-page"),
    path("market/exchange-rates/", exchange_rate_page, name="exchange-rate-page"),
    path("api/v1/news/", NewsList.as_view(), name="news-api-list"),
    path("api/v1/news/<int:pk>/", NewsDetail.as_view(), name="news-api-detail"),
    path("api/v1/briefs/", BriefListAPI.as_view(), name="brief-api-list"),
    path("api/v1/briefs/<int:pk>/", BriefDetailAPI.as_view(), name="brief-api-detail"),
    path("api/v1/plans/", include("procurement.urls")),
    path("api/v1/alerts/", include("alerts.urls")),
    path("api/v1/prices/", PriceList.as_view(), name="price-list"),
    path("api/v1/exchange-rates/", ExchangeRateList.as_view(), name="exchange-rate-list"),
    path("api/v1/internal/collectors/ico/", InternalIcoCollectView.as_view(), name="internal-collect-ico"),
    path("cms/", include(wagtailadmin_urls)),
]
