import React, { useCallback, useEffect, useRef, useState } from 'react';
import { embedDashboard } from '@superset-ui/embedded-sdk';
import {
  AlertCircle,
  ExternalLink,
  Layers,
  Maximize2,
  Minimize2,
  RefreshCw,
  Server,
  UploadCloud,
} from 'lucide-react';
import {
  SupersetDashboardItem,
  SupersetDashboardsStatus,
  fetchSupersetDashboards,
  fetchSupersetGuestToken,
  provisionSupersetDashboardsApi,
} from '../services/api';

interface SupersetEmbedDashboardProps {
  dashboardKey: 'd1' | 'd2' | 'd3' | 'd4';
}

export const SupersetEmbedDashboard: React.FC<SupersetEmbedDashboardProps> = ({
  dashboardKey,
}) => {
  const [status, setStatus] = useState<SupersetDashboardsStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [provisioning, setProvisioning] = useState(false);
  const [embedError, setEmbedError] = useState<string | null>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [reloadNonce, setReloadNonce] = useState(0);

  const mountRef = useRef<HTMLDivElement | null>(null);

  const loadStatus = useCallback(async () => {
    setLoading(true);
    setEmbedError(null);
    try {
      const res = await fetchSupersetDashboards();
      setStatus(res);
    } catch (err) {
      setEmbedError(
        err instanceof Error ? err.message : 'Không thể kiểm tra trạng thái Apache Superset.'
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStatus();
  }, [loadStatus]);

  const activeDashboard: SupersetDashboardItem | undefined =
    status?.dashboards.find((d) => d.key === dashboardKey) ?? status?.dashboards[0];

  useEffect(() => {
    const container = mountRef.current;
    if (!container) return;

    container.innerHTML = '';
    setEmbedError(null);

    if (!status?.available || !activeDashboard?.ready || !activeDashboard.embeddedId) {
      return;
    }

    let cancelled = false;
    const embeddedId = activeDashboard.embeddedId;
    const supersetDomain = status.supersetUrl;

    embedDashboard({
      id: embeddedId,
      supersetDomain,
      mountPoint: container,
      fetchGuestToken: async () => {
        const res = await fetchSupersetGuestToken(embeddedId);
        return res.token;
      },
      dashboardUiConfig: {
        hideTitle: false,
        hideChartControls: false,
        hideTab: false,
        filters: {
          visible: true,
          expanded: false,
        },
      },
    })
      .then(() => {
        if (cancelled) return;
        const iframe = container.querySelector('iframe');
        if (iframe) {
          iframe.style.width = '100%';
          iframe.style.height = '100%';
          iframe.style.border = 'none';
          iframe.style.minHeight = isFullscreen ? 'calc(100vh - 110px)' : '1150px';
        }
      })
      .catch((err) => {
        if (cancelled) return;
        setEmbedError(
          err instanceof Error
            ? `Lỗi nhúng Apache Superset: ${err.message}`
            : 'Không thể nhúng Dashboard từ Apache Superset.'
        );
      });

    return () => {
      cancelled = true;
      container.innerHTML = '';
    };
  }, [
    status,
    dashboardKey,
    activeDashboard?.embeddedId,
    activeDashboard?.ready,
    reloadNonce,
    isFullscreen,
  ]);

  const handleProvision = async () => {
    setProvisioning(true);
    setEmbedError(null);
    try {
      const updated = await provisionSupersetDashboardsApi();
      setStatus(updated);
      setReloadNonce((n) => n + 1);
    } catch (err) {
      setEmbedError(
        err instanceof Error
          ? err.message
          : 'Không thể tự động nạp Dashboard vào Apache Superset.'
      );
    } finally {
      setProvisioning(false);
    }
  };

  return (
    <div
      className={
        isFullscreen
          ? 'fixed inset-0 z-50 flex flex-col bg-[#F8FAFC] p-4'
          : 'space-y-3'
      }
    >
      {/* Compact Embedded Superset Toolbar */}
      <section className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-white px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
            <Layers className="h-4 w-4" />
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold text-slate-900">
              {activeDashboard?.title ?? `Apache Superset (${dashboardKey.toUpperCase()})`}
            </span>
            {(!status?.available || !activeDashboard?.ready) && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700">
                <AlertCircle className="h-3 w-3" />
                {status?.available ? 'Chưa nạp Dashboard' : 'Superset chưa kết nối (8088)'}
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {status?.available && !activeDashboard?.ready && (
            <button
              type="button"
              onClick={handleProvision}
              disabled={provisioning}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-60"
            >
              <UploadCloud className={`h-3.5 w-3.5 ${provisioning ? 'animate-bounce' : ''}`} />
              {provisioning ? 'Đang nạp...' : 'Nạp 4 Dashboard'}
            </button>
          )}

          <button
            type="button"
            onClick={() => {
              loadStatus();
              setReloadNonce((n) => n + 1);
            }}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Làm mới
          </button>

          <a
            href={activeDashboard?.directUrl ?? status?.supersetUrl ?? 'http://localhost:8088'}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Mở trên Superset
          </a>

          <button
            type="button"
            onClick={() => setIsFullscreen((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
            title={isFullscreen ? 'Thu nhỏ' : 'Toàn màn hình'}
          >
            {isFullscreen ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
        </div>
      </section>

      {/* Embedded Superset Canvas */}
      <section
        className={`relative overflow-hidden rounded-xl border border-[#E2E8F0] bg-white ${
          isFullscreen ? 'flex-1' : 'min-h-[1150px]'
        }`}
      >
        {embedError && (
          <div className="m-4 flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{embedError}</span>
          </div>
        )}

        {loading && !status ? (
          <div className="flex h-[540px] flex-col items-center justify-center text-center">
            <RefreshCw className="h-7 w-7 animate-spin text-indigo-600" />
            <p className="mt-3 text-xs font-semibold text-slate-700">
              Đang kết nối Apache Superset và tải Dashboard...
            </p>
          </div>
        ) : !status?.available ? (
          <div className="flex h-[540px] flex-col items-center justify-center p-8 text-center">
            <Server className="h-8 w-8 text-indigo-600" />
            <h3 className="mt-3 font-display text-sm font-bold text-slate-900">
              Apache Superset chưa chạy tại {status?.supersetUrl ?? 'http://localhost:8088'}
            </h3>
            <p className="mt-1 max-w-md text-xs text-slate-500">
              Hãy khởi chạy container <code>kilnscope-superset</code> bằng Docker Compose, sau đó
              nhấn nút <strong>Làm mới</strong> ở trên.
            </p>
          </div>
        ) : !activeDashboard?.ready ? (
          <div className="flex h-[540px] flex-col items-center justify-center p-8 text-center">
            <UploadCloud className="h-9 w-9 text-indigo-600" />
            <h3 className="mt-3 font-display text-sm font-bold text-slate-900">
              Dashboard chưa được nạp trên Apache Superset
            </h3>
            <button
              type="button"
              onClick={handleProvision}
              disabled={provisioning}
              className="mt-3 inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-60"
            >
              <UploadCloud className="h-4 w-4" />
              {provisioning ? 'Đang nạp 4 Dashboard...' : 'Nạp 4 Dashboard vào Superset'}
            </button>
          </div>
        ) : null}

        <div
          ref={mountRef}
          className={`w-full ${
            status?.available && activeDashboard?.ready
              ? isFullscreen
                ? 'h-full min-h-[calc(100vh-110px)]'
                : 'min-h-[1150px]'
              : 'hidden'
          }`}
        />
      </section>
    </div>
  );
};
