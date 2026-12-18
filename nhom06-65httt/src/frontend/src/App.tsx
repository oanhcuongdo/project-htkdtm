import React, { useCallback, useEffect, useState } from 'react';
import {
  Building2,
  Database,
  HeartHandshake,
  Layers,
  LayoutDashboard,
  Menu,
  Palette,
  RotateCcw,
  ShoppingCart,
  X,
} from 'lucide-react';
import {
  CategoryMeta,
  CountryMeta,
  TradeFactRecord,
} from './data/marketOverviewData';
import { CountrySentimentMetric } from './data/sentimentData';
import { DataSchemaModal } from './components/DataSchemaModal';
import { KilnScopeLogo } from './components/KilnScopeLogo';
import { OrderRecommendationModule } from './components/OrderRecommendationModule';
import { SupersetEmbedDashboard } from './components/SupersetEmbedDashboard';
import {
  DomesticSupplier,
  SupplierProduct,
} from './data/suppliersData';
import {
  DatabaseSchemaStatus,
  OrderPlanSaveRequest,
  SavedOrderRecommendation,
  fetchDashboardBootstrap,
  fetchDatabaseSchema,
  saveOrderRecommendationsApi,
} from './services/api';

type NavModuleId =
  | 'dashboard1'
  | 'dashboard2'
  | 'dashboard3'
  | 'dashboard4'
  | 'decision';

const DASHBOARD_TO_SUPERSET_KEY: Partial<Record<NavModuleId, 'd1' | 'd2' | 'd3' | 'd4'>> = {
  dashboard1: 'd1',
  dashboard2: 'd2',
  dashboard3: 'd3',
  dashboard4: 'd4',
};

const NAV_ITEMS: {
  id: NavModuleId;
  label: string;
  shortTag: string;
  icon: React.ReactNode;
  ready: boolean;
  description: string;
}[] = [
  {
    id: 'dashboard1',
    label: 'Tổng quan thị trường',
    shortTag: 'Dashboard 1',
    icon: <LayoutDashboard className="h-4 w-4" />,
    ready: true,
    description: 'Giá trị nhập khẩu, tốc độ tăng trưởng, so sánh các quốc gia.',
  },
  {
    id: 'dashboard2',
    label: 'Phân tích thị hiếu',
    shortTag: 'Dashboard 2',
    icon: <Palette className="h-4 w-4" />,
    ready: true,
    description: 'Nhóm sản phẩm, màu sắc, hình dạng, chất liệu & phong cách.',
  },
  {
    id: 'dashboard3',
    label: 'Phân tích khách hàng',
    shortTag: 'Dashboard 3',
    icon: <HeartHandshake className="h-4 w-4" />,
    ready: true,
    description: 'Điểm đánh giá, cảm xúc AI/NLP tích cực, trung lập & tiêu cực.',
  },
  {
    id: 'dashboard4',
    label: 'Sản phẩm & Nhà cung cấp',
    shortTag: 'Dashboard 4',
    icon: <Building2 className="h-4 w-4" />,
    ready: true,
    description: 'Giá nhập, năng lực cung ứng & mức độ phù hợp thị trường.',
  },
  {
    id: 'decision',
    label: 'Đề xuất đặt hàng',
    shortTag: 'DSS Module',
    icon: <ShoppingCart className="h-4 w-4" />,
    ready: true,
    description: 'Gợi ý sản phẩm, nhà cung cấp & số lượng đặt hàng tham khảo.',
  },
];

export function App() {
  const [activeNav, setActiveNav] = useState<NavModuleId>('dashboard1');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [schemaModalOpen, setSchemaModalOpen] = useState(false);

  // Shared state for PostgreSQL Backend API data (DSS Module & Schema Modal)
  const [loadingBootstrap, setLoadingBootstrap] = useState(true);
  const [backendConnected, setBackendConnected] = useState(false);
  const [bootstrapError, setBootstrapError] = useState<string | null>(null);
  const [schemaStatus, setSchemaStatus] = useState<DatabaseSchemaStatus | null>(null);
  const [availableYearsData, setAvailableYearsData] = useState<number[]>([]);
  const [countriesData, setCountriesData] = useState<CountryMeta[]>([]);
  const [categoriesData, setCategoriesData] = useState<CategoryMeta[]>([]);
  const [tradeFactsData, setTradeFactsData] = useState<TradeFactRecord[]>([]);
  const [countrySentimentsData, setCountrySentimentsData] = useState<CountrySentimentMetric[]>([]);
  const [suppliers, setSuppliers] = useState<DomesticSupplier[]>([]);
  const [supplierProducts, setSupplierProducts] = useState<SupplierProduct[]>([]);
  const [savedRecommendations, setSavedRecommendations] = useState<SavedOrderRecommendation[]>([]);

  const loadBootstrapData = useCallback(() => {
    setLoadingBootstrap(true);
    setBootstrapError(null);
    fetchDashboardBootstrap()
      .then((payload) => {
        setBackendConnected(true);
        setSchemaStatus(payload.schemaStatus);
        setAvailableYearsData(payload.availableYears ?? []);
        setCountriesData(payload.countries ?? []);
        setCategoriesData(payload.categories ?? []);
        setTradeFactsData(payload.tradeFacts ?? []);
        setCountrySentimentsData(payload.countrySentiments ?? []);
        setSuppliers(payload.suppliers ?? []);
        setSupplierProducts(payload.supplierProducts ?? []);
        setSavedRecommendations(payload.savedRecommendations ?? []);
      })
      .catch((err) => {
        setBackendConnected(false);
        setBootstrapError(
          err instanceof Error
            ? err.message
            : 'Không thể kết nối tới FastAPI Backend & PostgreSQL (ceramic_bi_db).'
        );
      })
      .finally(() => {
        setLoadingBootstrap(false);
      });
  }, []);

  useEffect(() => {
    loadBootstrapData();
  }, [loadBootstrapData]);

  const refreshSchemaStatus = () => {
    fetchDatabaseSchema()
      .then((st) => setSchemaStatus(st))
      .catch(() => undefined);
  };

  const handleSaveOrderPlan = async (payload: OrderPlanSaveRequest) => {
    const created = await saveOrderRecommendationsApi(payload);
    setSavedRecommendations((prev) => [...created, ...prev]);
    refreshSchemaStatus();
  };

  const supersetKey = DASHBOARD_TO_SUPERSET_KEY[activeNav];

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-slate-900">
      {/* Refined Dark Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-800/90 bg-[#0F172A] text-slate-100 lg:flex">
        {/* Brand */}
        <div className="border-b border-slate-800/80 px-5 py-4">
          <KilnScopeLogo size={38} subtitle="Nhóm 06 • 65HTTT" />
        </div>

        {/* Navigation */}
        <div className="flex-1 overflow-y-auto px-3 py-5">
          <p className="mb-2.5 px-3 text-[10px] font-semibold tracking-wider text-slate-500 uppercase">
            Phân hệ BI &amp; Quyết định
          </p>
          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const isActive = activeNav === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveNav(item.id)}
                  className={`group relative flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left transition-colors ${
                    isActive
                      ? 'border border-white/10 bg-white/[0.08] text-white'
                      : 'border border-transparent text-slate-400 hover:bg-white/[0.04] hover:text-slate-200'
                  }`}
                >
                  {isActive && (
                    <span className="absolute top-2 bottom-2 left-0 w-[3px] rounded-r-full bg-indigo-400" />
                  )}
                  <span className="flex items-center gap-2.5">
                    <span
                      className={`flex h-7 w-7 items-center justify-center rounded-md ${
                        isActive
                          ? 'bg-indigo-500/20 text-indigo-300'
                          : 'text-slate-400 group-hover:text-slate-200'
                      }`}
                    >
                      {item.icon}
                    </span>
                    <span>
                      <span className="block text-[10px] font-semibold tracking-wide text-slate-400 uppercase">
                        {item.shortTag}
                      </span>
                      <span className="block text-xs font-medium">{item.label}</span>
                    </span>
                  </span>
                  {item.ready ? (
                    <span
                      className="h-1.5 w-1.5 rounded-full bg-emerald-400"
                      title="Đã hoàn thiện"
                    />
                  ) : (
                    <span className="rounded bg-slate-800/90 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
                      Sắp có
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Compact Data Schema Trigger & ETL Footer */}
        <div className="space-y-2.5 border-t border-slate-800/80 p-3.5">
          <button
            type="button"
            onClick={() => setSchemaModalOpen(true)}
            className="flex w-full items-center justify-between rounded-lg border border-slate-800 bg-slate-900/80 px-3 py-2 text-left text-xs font-medium text-slate-300 transition hover:border-slate-700 hover:bg-slate-800/80 hover:text-white"
          >
            <span className="flex items-center gap-2">
              <Database className="h-3.5 w-3.5 text-indigo-400" />
              <span>CSDL &amp; Schema</span>
            </span>
            <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
              {schemaStatus
                ? `${schemaStatus.oltpTableCount + schemaStatus.olapTableCount} Bảng`
                : '21 Bảng'}
            </span>
          </button>

          <div className="flex items-center justify-between px-1 text-[11px] text-slate-500">
            <span>PostgreSQL</span>
            <span className="inline-flex items-center gap-1.5 font-medium text-emerald-400">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              {schemaStatus?.connectedToPostgres
                ? 'PostgreSQL Connected'
                : backendConnected
                  ? 'FastAPI Connected'
                  : 'Đang kết nối...'}
            </span>
          </div>
        </div>
      </aside>

      {/* Mobile Drawer Nav */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/60"
            onClick={() => setMobileMenuOpen(false)}
          />
          <div className="relative z-10 flex w-64 flex-col bg-[#0F172A] p-4 text-slate-100">
            <div className="mb-4 flex items-center justify-between">
              <KilnScopeLogo size={32} subtitle="Nhóm 06 • 65HTTT" />
              <button
                type="button"
                onClick={() => setMobileMenuOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <nav className="flex-1 space-y-1">
              {NAV_ITEMS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => {
                    setActiveNav(item.id);
                    setMobileMenuOpen(false);
                  }}
                  className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-xs font-medium ${
                    activeNav === item.id
                      ? 'border border-white/10 bg-white/[0.08] text-white'
                      : 'text-slate-400 hover:bg-white/[0.04]'
                  }`}
                >
                  {item.icon}
                  <span>
                    {item.shortTag}: {item.label}
                  </span>
                </button>
              ))}
            </nav>
            <button
              type="button"
              onClick={() => {
                setMobileMenuOpen(false);
                setSchemaModalOpen(true);
              }}
              className="mt-4 flex w-full items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-300"
            >
              <Database className="h-3.5 w-3.5 text-indigo-400" />
              <span>Data Schema</span>
            </button>
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Header */}
        <header className="sticky top-0 z-30 border-b border-[#E2E8F0] bg-white/90 backdrop-blur-md">
          <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileMenuOpen(true)}
                className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50 lg:hidden"
                aria-label="Mở menu"
              >
                <Menu className="h-5 w-5" />
              </button>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md border border-indigo-200/80 bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                    {NAV_ITEMS.find((i) => i.id === activeNav)?.shortTag}
                  </span>
                  <h1 className="font-display text-base font-bold tracking-tight text-slate-900 sm:text-lg">
                    {NAV_ITEMS.find((i) => i.id === activeNav)?.label}
                  </h1>
                </div>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {supersetKey && (
                <span className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white shadow-2xs">
                  <Layers className="h-3.5 w-3.5" />
                  Apache Superset
                </span>
              )}
            </div>
          </div>
        </header>

        {/* Body */}
        <main className="mx-auto w-full max-w-[1440px] flex-1 space-y-4 px-4 py-5 sm:px-6 lg:px-8">
          {supersetKey ? (
            <SupersetEmbedDashboard key={supersetKey} dashboardKey={supersetKey} />
          ) : loadingBootstrap && countriesData.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-[#E2E8F0] bg-white py-16 text-center">
              <Database className="h-8 w-8 animate-pulse text-indigo-600" />
              <p className="mt-3 font-display text-sm font-bold text-slate-900">
                Đang tải dữ liệu trực tiếp từ CSDL PostgreSQL (`ceramic_bi_db`)...
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Truy vấn 13 bảng OLTP ERD &amp; 8 bảng OLAP Star Schema qua FastAPI Backend
              </p>
            </div>
          ) : bootstrapError && countriesData.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-rose-200 bg-white py-16 text-center">
              <Database className="h-8 w-8 text-rose-600" />
              <p className="mt-3 font-display text-sm font-bold text-slate-900">
                Chưa kết nối được tới FastAPI Backend &amp; PostgreSQL (`ceramic_bi_db`)
              </p>
              <p className="mt-1 max-w-md text-xs text-slate-500">{bootstrapError}</p>
              <button
                type="button"
                onClick={loadBootstrapData}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Thử kết nối lại
              </button>
            </div>
          ) : (
            <OrderRecommendationModule
              countries={countriesData}
              categories={categoriesData}
              tradeFacts={tradeFactsData}
              availableYears={availableYearsData}
              countrySentiments={countrySentimentsData}
              suppliers={suppliers}
              products={supplierProducts}
              initialCountry="US"
              savedRecommendations={savedRecommendations}
              onSaveOrderPlan={handleSaveOrderPlan}
            />
          )}
        </main>
      </div>

      {/* Modals */}
      <DataSchemaModal
        open={schemaModalOpen}
        onClose={() => setSchemaModalOpen(false)}
        schemaStatus={schemaStatus}
      />
    </div>
  );
}

export default App;
