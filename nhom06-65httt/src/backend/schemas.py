"""Pydantic schemas dinh nghia cau truc du lieu API giua CSDL (OLTP/OLAP) va React Frontend."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

ProductCategoryId = Literal["all", "household", "decor", "tableware", "artisan"]
ConcreteCategoryId = Literal["household", "decor", "tableware", "artisan"]
QuarterId = Literal["Q1", "Q2", "Q3", "Q4"]
SentimentLabel = Literal["positive", "neutral", "negative"]
StrategyMode = Literal["balanced", "margin", "fast", "taste"]


class TableSchemaInfo(BaseModel):
    name: str
    layer: Literal["OLTP_ERD", "OLAP_STAR"]
    role: str
    rowCount: int
    description: str
    columns: list[str]


class DatabaseSchemaStatus(BaseModel):
    connectedToPostgres: bool
    activeSource: str
    dbHost: str
    dbPort: int
    dbName: str
    oltpTableCount: int
    olapTableCount: int
    totalOltpRows: int
    totalOlapRows: int
    lastUpdatedUtc: str
    tables: list[TableSchemaInfo]


class CategoryMetaSchema(BaseModel):
    id: ConcreteCategoryId
    name: str
    shortName: str
    hsCode: str
    color: str
    bgSoft: str
    textColor: str


class CountryMetaSchema(BaseModel):
    code: str
    name: str
    region: Literal["Bắc Mỹ", "Châu Á", "Châu Âu", "Châu Đại Dương"]
    flag: str
    color: str
    preferredStyle: str
    preferredColors: str
    tariffNote: str
    vnAdvantage: str


class TradeFactRecordSchema(BaseModel):
    year: int
    quarter: QuarterId
    countryCode: str
    categoryId: ConcreteCategoryId
    importValueUsdM: float
    importVolumeTons: int
    searchInterestIndex: int
    vietnamSharePct: float
    avgUnitPriceUsdKg: float


class CompetitorOriginSchema(BaseModel):
    name: str
    sharePct: float
    color: str


class CompetitorShareSchema(BaseModel):
    countryCode: str
    origins: list[CompetitorOriginSchema]


class TasteAttributeScoreSchema(BaseModel):
    name: str
    sharePct: float
    growthPct: float
    swatch: str | None = None


class PriceRangeShareSchema(BaseModel):
    label: str
    sharePct: float


class CountryTasteProfileSchema(BaseModel):
    countryCode: str
    platformBias: dict[str, int]
    avgPriceUsd: float
    topProductTypes: list[TasteAttributeScoreSchema]
    colors: list[TasteAttributeScoreSchema]
    shapes: list[TasteAttributeScoreSchema]
    materials: list[TasteAttributeScoreSchema]
    styles: list[TasteAttributeScoreSchema]
    priceRanges: list[PriceRangeShareSchema]
    summaryNote: str


class TrendingTasteComboSchema(BaseModel):
    id: str
    countryCode: str
    categoryId: ConcreteCategoryId
    productType: str
    color: str
    colorSwatch: str
    shape: str
    material: str
    style: str
    avgPriceUsd: float
    demandGrowthPct: float
    searchScore: int
    status: Literal["rising", "steady", "cooling"]


class RatingStarShareSchema(BaseModel):
    stars: int
    pct: float


class CountrySentimentMetricSchema(BaseModel):
    countryCode: str
    totalReviews: int
    avgRating: float
    positivePct: float
    neutralPct: float
    negativePct: float
    ratingDistribution: list[RatingStarShareSchema]


class AspectSentimentItemSchema(BaseModel):
    aspect: str
    praiseCount: int
    complaintCount: int
    praiseExample: str
    complaintExample: str


class CustomerReviewSampleSchema(BaseModel):
    id: str
    countryCode: str
    categoryId: ConcreteCategoryId
    platform: Literal["Amazon", "Etsy"]
    productName: str
    rating: int
    sentiment: SentimentLabel
    confidencePct: int
    aspectTags: list[str]
    reviewDate: str
    excerptVi: str
    excerptOrig: str


class NlpClassMetricSchema(BaseModel):
    label: str
    precision: float
    recall: float
    f1: float
    support: int


class NlpModelEvalMetricSchema(BaseModel):
    modelName: str
    datasetSplit: str
    accuracyPct: float
    macroF1Pct: float
    precisionPct: float
    recallPct: float
    perClass: list[NlpClassMetricSchema]


class DomesticSupplierSchema(BaseModel):
    id: str
    name: str
    village: str
    province: str
    monthlyCapacityUnits: int
    leadTimeDays: int
    certifications: list[str]
    reliabilityScore: int
    contactNote: str


class SupplierProductSchema(BaseModel):
    id: str
    sku: str
    name: str
    categoryId: ConcreteCategoryId
    supplierId: str
    color: str
    colorSwatch: str = "#E2E8F0"
    shape: str
    material: str
    style: str
    importCostUsd: float = Field(..., gt=0)
    exportRefPriceUsd: float = Field(..., gt=0)
    moqUnits: int = Field(..., ge=1)
    leadTimeDays: int = Field(..., ge=1)
    maxOrderUnitsMonth: int = Field(..., ge=1)
    marketFitByCountry: dict[str, int]
    notes: str = ""


class SupplierProductCreateRequest(BaseModel):
    id: str | None = None
    sku: str
    name: str
    categoryId: ConcreteCategoryId
    supplierId: str
    color: str
    colorSwatch: str = "#E2E8F0"
    shape: str
    material: str
    style: str
    importCostUsd: float = Field(..., gt=0)
    exportRefPriceUsd: float = Field(..., gt=0)
    moqUnits: int = Field(default=400, ge=1)
    leadTimeDays: int = Field(default=18, ge=1)
    maxOrderUnitsMonth: int = Field(default=8000, ge=1)
    marketFitByCountry: dict[str, int] = Field(default_factory=dict)
    notes: str = "Đã kiểm định chất lượng xuất khẩu."


class OrderPlanItemInput(BaseModel):
    productId: str
    sku: str
    productName: str
    supplierId: str
    supplierName: str
    quantity: int = Field(..., ge=1)
    unitCostUsd: float
    exportRefPriceUsd: float
    dssScore: int
    marketFitPct: int
    marginPct: float
    leadTimeDays: int


class OrderPlanSaveRequest(BaseModel):
    targetCountry: str
    quarter: QuarterId
    budgetUsd: float
    strategy: StrategyMode
    qualityPackagingNotes: str = "Gia cố hộp carton 2 lớp và xốp định hình chống sốc."
    items: list[OrderPlanItemInput]


class SavedOrderRecommendationSchema(BaseModel):
    recommendationId: int
    targetCountryCode: str
    targetCountryName: str
    quarter: str
    strategy: str
    productId: str
    sku: str
    productName: str
    supplierId: str
    supplierName: str
    attributeMatchScore: float
    marketDemandScore: float
    estimatedMarginPct: float
    overallMatchingScore: float
    recommendedOrderQty: int
    estimatedTotalCostUsd: float
    estimatedTotalCostVnd: float
    qualityPackagingNotes: str
    createdAt: str


class LiveReviewAnalyzeRequest(BaseModel):
    reviewText: str = Field(..., min_length=3)
    reviewTitle: str = ""
    ratingStars: int = Field(default=5, ge=1, le=5)


class LiveReviewAnalyzeResponse(BaseModel):
    sentimentLabel: str
    sentimentKey: SentimentLabel
    confidencePct: int
    aspects: list[dict[str, str]]


class DashboardBootstrapResponse(BaseModel):
    schemaStatus: DatabaseSchemaStatus
    availableYears: list[int]
    categories: list[CategoryMetaSchema]
    countries: list[CountryMetaSchema]
    tradeFacts: list[TradeFactRecordSchema]
    competitorShares: list[CompetitorShareSchema]
    tasteProfiles: list[CountryTasteProfileSchema]
    trendingCombos: list[TrendingTasteComboSchema]
    countrySentiments: list[CountrySentimentMetricSchema]
    aspectSentiments: list[AspectSentimentItemSchema]
    reviewSamples: list[CustomerReviewSampleSchema]
    nlpModelEvaluation: NlpModelEvalMetricSchema
    suppliers: list[DomesticSupplierSchema]
    supplierProducts: list[SupplierProductSchema]
    savedRecommendations: list[SavedOrderRecommendationSchema]
    warehouseSummary: dict[str, Any]
