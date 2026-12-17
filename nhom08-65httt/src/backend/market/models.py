from django.db import models
from django.db.models import Q


class Source(models.Model):
    code = models.SlugField(unique=True)
    name = models.CharField(max_length=120)

    class Meta:
        db_table = "market_source"


class RawDocument(models.Model):
    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    source_url = models.URLField(max_length=500)
    content_hash = models.CharField(max_length=64)
    payload = models.BinaryField()
    first_collected_at = models.DateTimeField()

    class Meta:
        db_table = "raw_document"
        constraints = [
            models.UniqueConstraint(
                fields=["source", "source_url", "content_hash"], name="raw_document_identity"
            ),
        ]


class CollectionRun(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"

    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    source_url = models.URLField(max_length=500)
    raw_document = models.ForeignKey(RawDocument, null=True, on_delete=models.PROTECT)
    started_at = models.DateTimeField(auto_now_add=True)
    collected_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.RUNNING)
    http_status = models.PositiveSmallIntegerField(null=True)
    rows_received = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    revised_count = models.PositiveIntegerField(default=0)
    unchanged_count = models.PositiveIntegerField(default=0)
    rejected_count = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)

    class Meta:
        db_table = "raw_collection_run"


class QualityIssue(models.Model):
    run = models.ForeignKey(CollectionRun, related_name="issues", on_delete=models.PROTECT)
    line = models.CharField(max_length=500)
    reason = models.CharField(max_length=200)

    class Meta:
        db_table = "raw_quality_issue"


class NewsArticle(models.Model):
    class QualityStatus(models.TextChoices):
        VALID = "valid", "Đủ metadata"
        PARTIAL = "partial", "Thiếu metadata tùy chọn"

    source = models.ForeignKey(Source, on_delete=models.PROTECT, related_name="news_articles")
    original_url = models.URLField(max_length=500)
    title = models.CharField(max_length=500)
    published_at = models.DateTimeField(null=True, blank=True)
    collected_at = models.DateTimeField()
    content_hash = models.CharField(max_length=64)
    quality_status = models.CharField(max_length=12, choices=QualityStatus)
    topic = models.CharField(max_length=100, blank=True)
    content_excerpt = models.TextField(blank=True)
    excerpt_permission_ref = models.CharField(max_length=200, blank=True)
    excerpt_permission_digest = models.CharField(max_length=64, blank=True)
    excerpt_permission_revoked = models.BooleanField(default=False)
    rss_description = models.CharField(max_length=1200, blank=True)
    article_highlights = models.TextField(blank=True)
    highlights_checked_hash = models.CharField(max_length=64, blank=True)

    class Meta:
        db_table = "news_article"
        constraints = [
            models.UniqueConstraint(
                fields=["source", "original_url"], name="news_source_url_identity"
            ),
        ]
        indexes = [
            models.Index(fields=["-published_at"], name="news_published_at_idx"),
            models.Index(fields=["source", "topic"], name="news_source_topic_idx"),
        ]


class NewsAnalysis(models.Model):
    """Identity of one input and configuration, shared by all its attempts."""

    article = models.ForeignKey(NewsArticle, on_delete=models.PROTECT, related_name="analysis_versions")
    dedup_key = models.CharField(max_length=64, unique=True)
    content_hash = models.CharField(max_length=64)
    input_hash = models.CharField(max_length=64)
    provider = models.CharField(max_length=64)
    model = models.CharField(max_length=255)
    schema_version = models.CharField(max_length=32)
    prompt_version = models.CharField(max_length=64)
    prompt_hash = models.CharField(max_length=64)

    class Meta:
        db_table = "news_analysis"


class NewsAnalysisAttempt(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "processing"
        SUCCEEDED = "succeeded"
        FAILED = "failed"

    analysis = models.ForeignKey(NewsAnalysis, on_delete=models.PROTECT, related_name="attempts")
    number = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=12, choices=Status)
    claim_token = models.UUIDField(unique=True, editable=False)
    claimed_at = models.DateTimeField()
    lease_expires_at = models.DateTimeField()
    finished_at = models.DateTimeField(null=True)
    result = models.JSONField(null=True)
    semantic_review = models.JSONField(default=list)
    error_code = models.CharField(max_length=64, blank=True)
    error_path = models.CharField(max_length=255, blank=True)

    class Meta:
        db_table = "news_analysis_attempt"
        constraints = [
            models.UniqueConstraint(fields=["analysis", "number"], name="news_analysis_attempt_number"),
            models.UniqueConstraint(
                fields=["analysis"],
                condition=Q(status__in=["processing", "succeeded"]),
                name="news_analysis_one_live_or_success",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="processing", finished_at__isnull=True, result__isnull=True, error_code="")
                    | Q(status="succeeded", finished_at__isnull=False, result__isnull=False, error_code="")
                    | (Q(status="failed", finished_at__isnull=False, result__isnull=True) & ~Q(error_code=""))
                ),
                name="news_analysis_attempt_outcome",
            ),
        ]
        indexes = [
            models.Index(
                fields=["lease_expires_at"], condition=Q(status="processing"),
                name="news_analysis_expiring",
            ),
        ]


class MarketBrief(models.Model):
    class Period(models.TextChoices):
        DAILY = "daily", "Theo ngày"
        WEEKLY = "weekly", "Theo tuần"

    period = models.CharField(max_length=6, choices=Period)
    period_start = models.DateField()
    period_end = models.DateField()
    as_of = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    snapshot_hash = models.CharField(max_length=64, unique=True)
    snapshot = models.JSONField()
    approval_status = models.CharField(max_length=12, default="draft")

    class Meta:
        db_table = "market_brief"
        indexes = [models.Index(fields=["period", "-period_start"], name="market_brief_period_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(period__in=["daily", "weekly"]), name="market_brief_valid_period"),
            models.CheckConstraint(condition=Q(period_end__gte=models.F("period_start")), name="market_brief_dates"),
        ]


class PriceSeries(models.Model):
    class PriceType(models.TextChoices):
        INDICATOR = "indicator", "Chỉ báo"
        DOMESTIC = "domestic", "Nội địa"
        FUTURES_REPUBLISHED = "futures_republished", "Kỳ hạn công bố lại"
        MONTHLY_BENCHMARK = "monthly_benchmark", "Benchmark tháng"

    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    code = models.SlugField(max_length=60)
    name = models.CharField(max_length=120)
    commodity = models.CharField(max_length=40)
    price_type = models.CharField(max_length=24, choices=PriceType)
    market = models.CharField(max_length=80)
    contract_code = models.CharField(max_length=30, blank=True)
    currency = models.CharField(max_length=3)
    unit = models.CharField(max_length=24)

    class Meta:
        db_table = "dw_price_series"
        constraints = [
            models.UniqueConstraint(fields=["source", "code"], name="price_series_identity"),
        ]


class PriceObservation(models.Model):
    series = models.ForeignKey(PriceSeries, on_delete=models.PROTECT)
    run = models.ForeignKey(CollectionRun, on_delete=models.PROTECT)
    effective_date = models.DateField()
    value = models.DecimalField(max_digits=14, decimal_places=4)
    revision = models.PositiveIntegerField(default=1)
    is_current = models.BooleanField(default=True)

    class Meta:
        db_table = "dw_price_observation"
        constraints = [
            models.UniqueConstraint(
                fields=["series", "effective_date", "revision"], name="price_revision_identity"
            ),
            models.UniqueConstraint(
                fields=["series", "effective_date"],
                condition=Q(is_current=True),
                name="price_one_current_revision",
            ),
            models.CheckConstraint(condition=Q(value__gt=0), name="price_value_positive"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="price_revision_positive"),
        ]
        indexes = [models.Index(fields=["-effective_date", "id"], condition=Q(is_current=True),
                                name="price_current_date_idx")]


class ExchangeRateObservation(models.Model):
    class RateType(models.TextChoices):
        CASH_BUY = "cash_buy", "Mua tiền mặt"
        TRANSFER_BUY = "transfer_buy", "Mua chuyển khoản"
        SELL = "sell", "Bán"
        REFERENCE = "reference", "Tham chiếu"

    source = models.ForeignKey(Source, on_delete=models.PROTECT)
    run = models.ForeignKey(CollectionRun, on_delete=models.PROTECT)
    currency_code = models.CharField(max_length=3)
    currency_name = models.CharField(max_length=100)
    rate_type = models.CharField(max_length=16, choices=RateType)
    effective_at = models.DateTimeField()
    value = models.DecimalField(max_digits=14, decimal_places=4)
    revision = models.PositiveIntegerField(default=1)
    is_current = models.BooleanField(default=True)

    class Meta:
        db_table = "dw_fx_observation"
        constraints = [
            models.UniqueConstraint(
                fields=["source", "currency_code", "rate_type", "effective_at", "revision"],
                name="fx_revision_identity",
            ),
            models.UniqueConstraint(
                fields=["source", "currency_code", "rate_type", "effective_at"],
                condition=Q(is_current=True),
                name="fx_one_current_revision",
            ),
            models.CheckConstraint(condition=Q(value__gt=0), name="fx_value_positive"),
            models.CheckConstraint(condition=Q(revision__gte=1), name="fx_revision_positive"),
        ]
        indexes = [models.Index(
            fields=["source", "currency_code", "rate_type", "-effective_at"],
            condition=Q(is_current=True),
            name="fx_current_latest_idx",
        )]
