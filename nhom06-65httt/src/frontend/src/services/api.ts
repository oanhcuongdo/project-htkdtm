import {
  CategoryMeta,
  CompetitorShare,
  CountryMeta,
  QuarterFilter,
  TradeFactRecord,
} from '../data/marketOverviewData';
import {
  AspectSentimentItem,
  CountrySentimentMetric,
  CustomerReviewSample,
  NlpModelEvalMetric,
  SentimentLabel,
} from '../data/sentimentData';
import { DomesticSupplier, SupplierProduct } from '../data/suppliersData';
import { CountryTasteProfile, TrendingTasteCombo } from '../data/tasteData';

export interface TableSchemaInfo {
  name: string;
  layer: 'OLTP_ERD' | 'OLAP_STAR';
  role: string;
  rowCount: number;
  description: string;
  columns: string[];
}

export interface DatabaseSchemaStatus {
  connectedToPostgres: boolean;
  activeSource: string;
  dbHost: string;
  dbPort: number;
  dbName: string;
  oltpTableCount: number;
  olapTableCount: number;
  totalOltpRows: number;
  totalOlapRows: number;
  lastUpdatedUtc: string;
  tables: TableSchemaInfo[];
}

export interface SavedOrderRecommendation {
  recommendationId: number;
  targetCountryCode: string;
  targetCountryName: string;
  quarter: string;
  strategy: string;
  productId: string;
  sku: string;
  productName: string;
  supplierId: string;
  supplierName: string;
  attributeMatchScore: number;
  marketDemandScore: number;
  estimatedMarginPct: number;
  overallMatchingScore: number;
  recommendedOrderQty: number;
  estimatedTotalCostUsd: number;
  estimatedTotalCostVnd: number;
  qualityPackagingNotes: string;
  createdAt: string;
}

export interface DashboardBootstrapPayload {
  schemaStatus: DatabaseSchemaStatus;
  availableYears: number[];
  categories: CategoryMeta[];
  countries: CountryMeta[];
  tradeFacts: TradeFactRecord[];
  competitorShares: CompetitorShare[];
  tasteProfiles: CountryTasteProfile[];
  trendingCombos: TrendingTasteCombo[];
  countrySentiments: CountrySentimentMetric[];
  aspectSentiments: AspectSentimentItem[];
  reviewSamples: CustomerReviewSample[];
  nlpModelEvaluation: NlpModelEvalMetric;
  suppliers: DomesticSupplier[];
  supplierProducts: SupplierProduct[];
  savedRecommendations: SavedOrderRecommendation[];
  warehouseSummary: {
    totalCountriesInDb: number;
    totalInternationalProducts: number;
    totalReviewsAnalyzed: number;
    totalAspectsExtracted: number;
    totalDomesticCatalogItems: number;
    top10GlobalMarkets: Record<string, unknown>[];
    breakoutKeywordsSample: Record<string, unknown>[];
  };
}

export interface OrderPlanItemInput {
  productId: string;
  sku: string;
  productName: string;
  supplierId: string;
  supplierName: string;
  quantity: number;
  unitCostUsd: number;
  exportRefPriceUsd: number;
  dssScore: number;
  marketFitPct: number;
  marginPct: number;
  leadTimeDays: number;
}

export interface OrderPlanSaveRequest {
  targetCountry: string;
  quarter: Exclude<QuarterFilter, 'all'>;
  budgetUsd: number;
  strategy: 'balanced' | 'margin' | 'fast' | 'taste';
  qualityPackagingNotes?: string;
  items: OrderPlanItemInput[];
}

export interface LiveReviewAnalyzeResponse {
  sentimentLabel: string;
  sentimentKey: SentimentLabel;
  confidencePct: number;
  aspects: {
    aspectCategory: string;
    aspectSentiment: string;
    extractedPhrase: string;
  }[];
}

const API_BASE =
  (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE_URL ??
  'http://localhost:8000';

async function requestJson<T>(path: string, options?: RequestInit): Promise<T> {
  // Thu goi qua relative path (/api/...) neu chay cung Vite proxy, fallback sang http://localhost:8000
  const urlsToTry = path.startsWith('http')
    ? [path]
    : [path, `${API_BASE}${path}`];

  let lastError: unknown = null;
  for (const url of urlsToTry) {
    try {
      const response = await fetch(url, {
        headers: {
          'Content-Type': 'application/json',
          ...(options?.headers ?? {}),
        },
        ...options,
      });
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }
      return (await response.json()) as T;
    } catch (err) {
      lastError = err;
    }
  }
  throw lastError instanceof Error ? lastError : new Error('Khong the ket noi Backend API');
}

export async function fetchDashboardBootstrap(): Promise<DashboardBootstrapPayload> {
  return requestJson<DashboardBootstrapPayload>('/api/dashboard/bootstrap');
}

export async function fetchDatabaseSchema(): Promise<DatabaseSchemaStatus> {
  return requestJson<DatabaseSchemaStatus>('/api/database/schema');
}

export async function fetchDatabaseTablePreview(
  tableName: string,
  limit = 20
): Promise<{ table: string; limit: number; returnedRows: number; rows: Record<string, unknown>[] }> {
  return requestJson(`/api/database/tables/${encodeURIComponent(tableName)}?limit=${limit}`);
}

export async function createSupplierProductApi(
  product: SupplierProduct
): Promise<SupplierProduct> {
  return requestJson<SupplierProduct>('/api/products', {
    method: 'POST',
    body: JSON.stringify(product),
  });
}

export async function updateSupplierProductApi(
  product: SupplierProduct
): Promise<SupplierProduct> {
  return requestJson<SupplierProduct>(`/api/products/${encodeURIComponent(product.id)}`, {
    method: 'PUT',
    body: JSON.stringify(product),
  });
}

export async function deleteSupplierProductApi(
  productId: string
): Promise<{ deleted: boolean; id: string }> {
  return requestJson<{ deleted: boolean; id: string }>(
    `/api/products/${encodeURIComponent(productId)}`,
    {
      method: 'DELETE',
    }
  );
}

export async function saveOrderRecommendationsApi(
  payload: OrderPlanSaveRequest
): Promise<SavedOrderRecommendation[]> {
  return requestJson<SavedOrderRecommendation[]>('/api/recommendations/save', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function analyzeReviewLiveApi(payload: {
  reviewTitle?: string;
  reviewText: string;
  ratingStars: number;
}): Promise<LiveReviewAnalyzeResponse> {
  return requestJson<LiveReviewAnalyzeResponse>('/api/sentiment/analyze', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export interface SupersetDashboardItem {
  key: 'd1' | 'd2' | 'd3' | 'd4' | string;
  id: number | null;
  slug: string;
  shortTag: string;
  title: string;
  description: string;
  embeddedId: string | null;
  directUrl: string;
  ready: boolean;
}

export interface SupersetDashboardsStatus {
  available: boolean;
  provisioned: boolean;
  supersetUrl: string;
  message: string;
  dashboards: SupersetDashboardItem[];
}

export async function fetchSupersetDashboards(): Promise<SupersetDashboardsStatus> {
  return requestJson<SupersetDashboardsStatus>('/api/superset/dashboards');
}

export async function provisionSupersetDashboardsApi(): Promise<SupersetDashboardsStatus> {
  return requestJson<SupersetDashboardsStatus>('/api/superset/provision', {
    method: 'POST',
  });
}

export async function fetchSupersetGuestToken(
  embeddedId: string
): Promise<{ token: string; embeddedId: string; supersetUrl: string }> {
  return requestJson<{ token: string; embeddedId: string; supersetUrl: string }>(
    '/api/superset/guest-token',
    {
      method: 'POST',
      body: JSON.stringify({ embeddedId }),
    }
  );
}
