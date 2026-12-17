
from django.conf import settings
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path, reverse_lazy
from wagtail.admin import urls as wagtailadmin_urls

from cafeflow import procurement_plan_views as plans
from cafeflow.assistant_views import assistant_page, assistant_query_api
from cafeflow.bi_navigation import bi_home
from cafeflow.brief_views import BriefDetailAPI, BriefListAPI, brief_detail, brief_list
from cafeflow.news_api import NewsDetail, NewsList
from cafeflow.procurement_views import procurement_page
from cafeflow.preview_views import alerts_page, alert_detail_page, alert_history_page
from cafeflow.views import news_detail, news_list, overview, sources_page
from market.collection_run_api import CollectionRunDetail, CollectionRunList
from market.internal_views import (
    InternalCollectionAlertsView,
    InternalGiacapheNewsHighlightsView,
    InternalGiacaphePriceCollectView,
    InternalFrankfurterCollectView,
    InternalVcbCollectView,
    InternalGiacapheNewsCollectView,
    InternalGiacapheNewsStatusView,
    InternalIcoCollectView,
)
from market.views import ExchangeRateList, PriceList, exchange_rate_page, price_page

urlpatterns = [
    path("", overview, name="overview"),
    path("sources/", sources_page, name="sources-page"),
    path("login/", LoginView.as_view(template_name="cafeflow/login.html", redirect_authenticated_user=True), name="login"),
    path("logout/", LogoutView.as_view(next_page=reverse_lazy("overview")), name="logout"),
    path("bi/", bi_home, name="bi-home"),
    path(
        "bi/login/",
        LoginView.as_view(template_name="cafeflow/login.html", next_page=reverse_lazy("bi-home"), redirect_authenticated_user=True),
        name="bi-login",
    ),
    path("news/", news_list, name="news-list"),
    path(
        "news/login/",
        LoginView.as_view(template_name="cafeflow/login.html", next_page=reverse_lazy("news-list"), redirect_authenticated_user=True),
        name="news-login",
    ),
    path("news/<int:news_id>/", news_detail, name="news-detail"),
    path("briefs/", brief_list, name="brief-list"),
    path("briefs/login/", LoginView.as_view(template_name="cafeflow/login.html",
                                            next_page=reverse_lazy("brief-list"),
                                            redirect_authenticated_user=True), name="brief-login"),
    path("briefs/<int:pk>/", brief_detail, name="brief-detail"),
    path("alerts/", alerts_page, name="alerts-page"),
    path("alerts/<int:alert_id>/", alert_detail_page, name="alert-detail-page"),
    path("alerts/history/", alert_history_page, name="alert-history-page"),
    path("assistant/", assistant_page, name="assistant-page"),
    path("api/v1/assistant/query/", assistant_query_api, name="assistant-query-api"),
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
        LoginView.as_view(template_name="cafeflow/login.html", next_page=reverse_lazy("procurement-page"), redirect_authenticated_user=True),
        name="procurement-login",
    ),
    path("market/", price_page, name="price-page"),
    path("market/exchange-rates/", exchange_rate_page, name="exchange-rate-page"),
    path("api/v1/news/", NewsList.as_view(), name="news-api-list"),
    path("api/v1/news/<int:pk>/", NewsDetail.as_view(), name="news-api-detail"),
    path("api/v1/briefs/", BriefListAPI.as_view(), name="brief-api-list"),
    path("api/v1/briefs/<int:pk>/", BriefDetailAPI.as_view(), name="brief-api-detail"),
    path("api/v1/plans/", include("procurement.urls")),
    path("api/v1/crm/", include("crm_integration.urls")),
    path("api/v1/alerts/", include("alerts.urls")),
    path("api/v1/prices/", PriceList.as_view(), name="price-list"),
    path("api/v1/exchange-rates/", ExchangeRateList.as_view(), name="exchange-rate-list"),
    path("api/v1/collection-runs/", CollectionRunList.as_view(), name="collection-run-list"),
    path("api/v1/collection-runs/<int:pk>/", CollectionRunDetail.as_view(), name="collection-run-detail"),
    path("api/v1/internal/collectors/frankfurter/", InternalFrankfurterCollectView.as_view(),
         name="internal-collect-frankfurter"),
    path("api/v1/internal/collectors/vcb/", InternalVcbCollectView.as_view(), name="internal-collect-vcb"),
    path("api/v1/internal/collectors/giacaphe/", InternalGiacaphePriceCollectView.as_view(),
         name="internal-collect-giacaphe"),
    path("api/v1/internal/collection-runs/<int:pk>/alerts/", InternalCollectionAlertsView.as_view(),
         name="internal-collection-alerts"),
    path("api/v1/internal/collection-runs/<int:pk>/news-highlights/", InternalGiacapheNewsHighlightsView.as_view(),
         name="internal-giacaphe-news-highlights"),
    path("api/v1/internal/collectors/ico/", InternalIcoCollectView.as_view(), name="internal-collect-ico"),
    path("api/v1/internal/collectors/giacaphe-news/", InternalGiacapheNewsCollectView.as_view(),
         name="internal-collect-giacaphe-news"),
    path("api/v1/internal/collectors/giacaphe-news/status/", InternalGiacapheNewsStatusView.as_view(),
         name="internal-giacaphe-news-status"),
    path("cms/", include(wagtailadmin_urls)),
]

if settings.DEBUG:
    urlpatterns += [path("__preview/", include("cafeflow.preview_urls"))]
