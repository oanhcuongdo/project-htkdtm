from rest_framework import generics, permissions, serializers
from rest_framework.authentication import SessionAuthentication
from rest_framework.pagination import PageNumberPagination
from rest_framework.renderers import JSONRenderer
from rest_framework.views import exception_handler

from cafeflow.news_read import can_read_news, filter_news, news_source_url, readable_news
from market.models import NewsArticle


class NewsAccess(permissions.BasePermission):
    def has_permission(self, request, view):
        return can_read_news(request.user)


class NewsFilters(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True, max_length=200)
    source = serializers.SlugField(required=False, allow_blank=True, max_length=50)
    topic = serializers.CharField(required=False, allow_blank=True, max_length=100)
    published_from = serializers.DateField(required=False)
    published_to = serializers.DateField(required=False)

    def validate(self, attrs):
        start = attrs.get("published_from")
        end = attrs.get("published_to")
        if start and end and start > end:
            raise serializers.ValidationError({"published_to": "End date must be on or after the start date."})
        return attrs


class NewsArticleSerializer(serializers.ModelSerializer):
    source = serializers.CharField(source="source.code", read_only=True)
    source_name = serializers.CharField(source="source.name", read_only=True)
    source_url = serializers.SerializerMethodField()
    # Keep the response key for compatibility while withholding unlicensed excerpts.
    excerpt = serializers.SerializerMethodField()
    topics = serializers.SerializerMethodField()
    analysis_status = serializers.SerializerMethodField()
    analysis = serializers.SerializerMethodField()

    class Meta:
        model = NewsArticle
        fields = (
            "id", "title", "source", "source_name", "source_url", "published_at", "collected_at",
            "excerpt", "topics", "quality_status", "analysis_status", "analysis",
        )

    def get_source_url(self, article):
        return news_source_url(article)

    def get_excerpt(self, article):
        return ""

    def get_topics(self, article):
        return [article.topic] if article.topic else []

    def _resolve_analysis(self, article):
        cache = self.context.setdefault("_analysis_cache", {})
        if article.pk not in cache:
            from cafeflow.news_analysis_read import resolve_article_analysis
            cache[article.pk] = resolve_article_analysis(article)
        return cache[article.pk]

    def get_analysis_status(self, article):
        return self._resolve_analysis(article)["status"]

    def get_analysis(self, article):
        return self._resolve_analysis(article)["analysis"]


class NewsPagination(PageNumberPagination):
    page_size = 25


def news_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, serializers.ValidationError):
        response.data = {"code": "validation_error", "detail": "Check the query filters.", "fields": response.data}
    else:
        detail = response.data["detail"]
        response.data = {"code": detail.code, "detail": str(detail), "fields": {}}
    return response


class NewsAPIView(generics.GenericAPIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [NewsAccess]
    renderer_classes = [JSONRenderer]
    serializer_class = NewsArticleSerializer
    pagination_class = NewsPagination

    def get_queryset(self):
        return readable_news()

    def get_exception_handler(self):
        return news_exception_handler


class NewsList(generics.ListAPIView, NewsAPIView):
    def get_queryset(self):
        filters = NewsFilters(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        return filter_news(super().get_queryset(), filters.validated_data)


class NewsDetail(generics.RetrieveAPIView, NewsAPIView):
    pass
