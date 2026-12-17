from django.urls import path

from .views import AlertActions, AlertAssigneeList, AlertAssignmentView, AlertDetail, AlertHistoryList, AlertList


urlpatterns = [
    path("history/", AlertHistoryList.as_view(), name="alert-api-history"),
    path("", AlertList.as_view(), name="alert-api-list"),
    path("assignees/", AlertAssigneeList.as_view(), name="alert-api-assignees"),
    path("<int:pk>/", AlertDetail.as_view(), name="alert-api-detail"),
    path("<int:pk>/actions/", AlertActions.as_view(), name="alert-api-actions"),
    path("<int:pk>/assignment/", AlertAssignmentView.as_view(), name="alert-api-assignment"),
]
