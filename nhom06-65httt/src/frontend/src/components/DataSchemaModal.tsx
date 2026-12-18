import React, { useState } from 'react';
import { Database, Eye, GitBranch, Layers, Server, X } from 'lucide-react';
import {
  DatabaseSchemaStatus,
  fetchDatabaseTablePreview,
} from '../services/api';

interface DataSchemaModalProps {
  open: boolean;
  onClose: () => void;
  schemaStatus?: DatabaseSchemaStatus | null;
}

export const DataSchemaModal: React.FC<DataSchemaModalProps> = ({
  open,
  onClose,
  schemaStatus,
}) => {
  const [activeLayer, setActiveLayer] = useState<'OLAP_STAR' | 'OLTP_ERD'>('OLAP_STAR');
  const [previewTable, setPreviewTable] = useState<string | null>(null);
  const [previewRows, setPreviewRows] = useState<Record<string, unknown>[]>([]);
  const [previewLoading, setPreviewLoading] = useState(false);

  if (!open) return null;

  const allTables = schemaStatus?.tables ?? [];
  const visibleTables = allTables.filter((t) => t.layer === activeLayer);

  const handlePreviewTable = async (tableName: string) => {
    if (previewTable === tableName) {
      setPreviewTable(null);
      return;
    }
    setPreviewTable(tableName);
    setPreviewLoading(true);
    try {
      const res = await fetchDatabaseTablePreview(tableName, 8);
      setPreviewRows(res.rows);
    } catch {
      setPreviewRows([]);
    } finally {
      setPreviewLoading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-[2px]"
      onClick={onClose}
    >
      <div
        className="w-full max-w-3xl overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-indigo-600">
              <Database className="h-4.5 w-4.5" />
            </div>
            <div>
              <h2 className="font-display text-base font-bold text-slate-900">
                Kiến trúc CSDL PostgreSQL (`ceramic_bi_db`) — 21 Bảng OLTP & Star Schema
              </h2>
              <p className="text-xs text-slate-500">
                Kết nối trực tiếp qua FastAPI Backend • Nguồn ETL: UN Comtrade • ITC Trade Map • Google Trends • Amazon/Etsy • Minh Long 1 & Bát Tràng
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
            aria-label="Đóng Data Schema"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="max-h-[78vh] space-y-4 overflow-y-auto p-6">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Server className="h-3.5 w-3.5 text-indigo-600" />
                Database & Backend
              </div>
              <p className="mt-1 text-xs text-slate-600 tabular-nums">
                Host: <strong>{schemaStatus?.dbHost ?? 'localhost'}:{schemaStatus?.dbPort ?? 5432}</strong> • DB:{' '}
                <strong className="font-mono">{schemaStatus?.dbName ?? 'ceramic_bi_db'}</strong>
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Layers className="h-3.5 w-3.5 text-indigo-600" />
                Quy mô Kho dữ liệu
              </div>
              <p className="mt-1 text-xs text-slate-600 tabular-nums">
                <strong>{(schemaStatus?.totalOltpRows ?? 0).toLocaleString('en-US')}</strong> dòng OLTP ({schemaStatus?.oltpTableCount ?? 13} bảng) •{' '}
                <strong>{(schemaStatus?.totalOlapRows ?? 0).toLocaleString('en-US')}</strong> dòng OLAP ({schemaStatus?.olapTableCount ?? 8} bảng)
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <GitBranch className="h-3.5 w-3.5 text-emerald-600" />
                Trạng thái Kết nối API
              </div>
              <p className="mt-1 text-xs font-medium text-emerald-700">
                {schemaStatus?.connectedToPostgres
                  ? 'PostgreSQL Live Connected'
                  : 'Đang chờ kết nối PostgreSQL Backend'}
              </p>
            </div>
          </div>

          {/* Layer Switcher Tabs */}
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs font-medium">
              <button
                type="button"
                onClick={() => setActiveLayer('OLAP_STAR')}
                className={`rounded-md px-3 py-1.5 transition ${
                  activeLayer === 'OLAP_STAR'
                    ? 'bg-white font-semibold text-slate-900 shadow-2xs'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Kho dữ liệu OLAP Star Schema ({schemaStatus?.olapTableCount ?? 8} bảng)
              </button>
              <button
                type="button"
                onClick={() => setActiveLayer('OLTP_ERD')}
                className={`rounded-md px-3 py-1.5 transition ${
                  activeLayer === 'OLTP_ERD'
                    ? 'bg-white font-semibold text-slate-900 shadow-2xs'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                CSDL Quan hệ OLTP ERD 3NF ({schemaStatus?.oltpTableCount ?? 13} bảng)
              </button>
            </div>
            <span className="text-[11px] text-slate-500">
              Nhấn &ldquo;Xem mẫu dữ liệu&rdquo; để truy vấn trực tiếp từ PostgreSQL
            </span>
          </div>

          <div className="space-y-2.5">
            {visibleTables.map((tbl) => {
              const isPreviewing = previewTable === tbl.name;

              return (
                <div
                  key={tbl.name}
                  className="rounded-xl border border-slate-200 bg-white p-3.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-slate-900">
                        {tbl.name}
                      </span>
                      <span
                        className={`rounded-md px-2 py-0.5 text-[10px] font-semibold ${
                          tbl.role.includes('Fact') || tbl.role.includes('DSS')
                            ? 'bg-indigo-50 text-indigo-700'
                            : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {tbl.role}
                      </span>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="rounded bg-emerald-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-700 tabular-nums">
                        {tbl.rowCount.toLocaleString('en-US')} dòng
                      </span>
                      <button
                        type="button"
                        onClick={() => handlePreviewTable(tbl.name)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700"
                      >
                        <Eye className="h-3 w-3" />
                        {isPreviewing ? 'Ẩn dữ liệu' : 'Xem mẫu dữ liệu'}
                      </button>
                    </div>
                  </div>
                  <p className="mt-1 text-xs text-slate-500">{tbl.description}</p>
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {tbl.columns.map((col) => (
                      <span
                        key={col}
                        className="rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] text-slate-600"
                      >
                        {col}
                      </span>
                    ))}
                  </div>

                  {isPreviewing && (
                    <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                      {previewLoading ? (
                        <p className="py-2 text-center text-xs text-slate-500">
                          Đang truy vấn bảng `{tbl.name}` từ PostgreSQL...
                        </p>
                      ) : previewRows.length === 0 ? (
                        <p className="py-2 text-center text-xs text-slate-400">
                          Bảng hiện chưa có bản ghi.
                        </p>
                      ) : (
                        <table className="w-full border-collapse text-left text-[11px] tabular-nums">
                          <thead>
                            <tr className="border-b border-slate-200 text-slate-500">
                              {Object.keys(previewRows[0]).slice(0, 6).map((k) => (
                                <th key={k} className="px-2 py-1 font-mono font-semibold">
                                  {k}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-200/60">
                            {previewRows.slice(0, 5).map((r, i) => (
                              <tr key={i}>
                                {Object.keys(previewRows[0]).slice(0, 6).map((k) => (
                                  <td
                                    key={k}
                                    className="max-w-44 truncate px-2 py-1 text-slate-700"
                                  >
                                    {String(r[k] ?? '')}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};
