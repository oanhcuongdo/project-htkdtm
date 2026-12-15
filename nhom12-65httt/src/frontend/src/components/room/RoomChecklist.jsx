
import { useState, useEffect } from 'react';

import {
  ClipboardCheck,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  RotateCcw
} from 'lucide-react';

import {
  CHECKLIST_GROUPS,
  CHECKLIST_ITEMS,
  CHECKLIST_TOTAL
} from '../../data/roomChecklist';

// ==========================================
// CAU HINH LOCAL STORAGE
// ==========================================

const STORAGE_PREFIX = 'smartrent_room_checklist_v1:';

const VALID_ITEM_IDS = new Set(
  CHECKLIST_ITEMS.map(item => item.id)
);

// Doc du lieu checklist da luu
function loadChecklist(storageKey) {
  if (!storageKey) return [];

  try {
    const saved = localStorage.getItem(storageKey);

    if (!saved) return [];

    const parsed = JSON.parse(saved);

    if (!Array.isArray(parsed)) {
      return [];
    }

    // Loai bo ID khong hop le va trung lap
    return [
      ...new Set(
        parsed.filter(id => VALID_ITEM_IDS.has(id))
      )
    ];

  } catch {
    return [];
  }
}

// ==========================================
// COMPONENT ROOM CHECKLIST
// ==========================================

export default function RoomChecklist({ factId }) {

  // Tao khoa luu tru rieng cho tung phong
  const storageKey =
    typeof factId === 'string' && factId.trim()
      ? STORAGE_PREFIX + factId.trim().toLowerCase()
      : null;

  // Khoi tao trang thai tu Local Storage
  const [completedIds, setCompletedIds] = useState(
    () => loadChecklist(storageKey)
  );

  const [storageError, setStorageError] = useState(false);
  const [expanded, setExpanded] = useState(false);

  // ==========================================
  // TU DONG LUU TRANG THAI CHECKLIST
  // ==========================================

  useEffect(() => {
    if (!storageKey) {
      setStorageError(true);
      return;
    }

    try {
      if (completedIds.length === 0) {
        localStorage.removeItem(storageKey);
      } else {
        localStorage.setItem(
          storageKey,
          JSON.stringify(completedIds)
        );
      }

      setStorageError(false);

    } catch {
      setStorageError(true);
    }

  }, [storageKey, completedIds]);

  // ==========================================
  // XU LY TICH VA BO TICH CHECKBOX
  // ==========================================

  function toggleItem(itemId) {
    if (!VALID_ITEM_IDS.has(itemId)) {
      return;
    }

    setCompletedIds(previous =>
      previous.includes(itemId)
        ? previous.filter(id => id !== itemId)
        : [...previous, itemId]
    );
  }

  // ==========================================
  // TINH TIEN DO CHECKLIST
  // ==========================================

  const completedCount = completedIds.length;

  const remainingCount =
    CHECKLIST_TOTAL - completedCount;

  const progress =
    CHECKLIST_TOTAL > 0
      ? Math.round(
          completedCount / CHECKLIST_TOTAL * 100
        )
      : 0;

  const isComplete =
    CHECKLIST_TOTAL > 0 &&
    completedCount === CHECKLIST_TOTAL;

  // ==========================================
  // DAT LAI CHECKLIST
  // ==========================================

  function resetChecklist() {
    setCompletedIds([]);
  }

  // ==========================================
  // GIAO DIEN
  // ==========================================

  return (
    <section className="rounded-3xl border border-teal-100 bg-white p-5 sm:p-6">

      {/* TIEU DE */}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <ClipboardCheck className="h-6 w-6 shrink-0 text-teal-700" />
          <div>
            <h2 className="text-lg font-bold text-[#134E4A]">
              Checklist đi xem phòng
            </h2>
            <p className="text-xs text-slate-500">
              {storageError
                ? 'Không thể lưu checklist trên trình duyệt.'
                : 'Lưu tự động trên trình duyệt · Đánh dấu tiêu chí đã kiểm tra trực tiếp.'}
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setExpanded(prev => !prev)}
          aria-expanded={expanded}
          className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-teal-200 bg-teal-50/70 px-3.5 py-2 text-xs font-semibold text-[#134E4A] transition hover:bg-teal-100 sm:text-sm"
        >
          {expanded ? 'Thu gọn chi tiết' : `Mở checklist (${CHECKLIST_TOTAL} tiêu chí)`}
          {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>
      </div>

      {/* TIEN DO TONG THE */}

      <div className="mt-5 rounded-2xl border border-teal-100 bg-teal-50 p-4">

        <div className="flex flex-wrap items-center justify-between gap-3">

          <div>

            <p className="text-sm font-medium text-teal-900">
              Tiến độ kiểm tra phòng
            </p>

            <p className="mt-1 text-sm text-slate-600">
              Đã kiểm tra {completedCount}/{CHECKLIST_TOTAL} tiêu chí
            </p>

          </div>

          <span className="text-2xl font-extrabold text-teal-800">
            {progress}%
          </span>

        </div>

        {/* THANH TIEN DO */}

        <div
          role="progressbar"
          aria-label="Tiến độ kiểm tra phòng"
          aria-valuemin={0}
          aria-valuemax={CHECKLIST_TOTAL}
          aria-valuenow={completedCount}
          className="mt-4 h-3 overflow-hidden rounded-full bg-teal-100"
        >

          <div
            className="h-full rounded-full bg-teal-700 transition-all duration-300"
            style={{
              width: `${progress}%`
            }}
          />

        </div>

        {/* THONG BAO HOAN THANH */}

        {isComplete && (
          <div
            role="status"
            className="mt-4 flex items-center gap-2 rounded-xl bg-emerald-100 p-3 text-sm font-semibold text-emerald-800"
          >

            <CheckCircle2 className="h-5 w-5 shrink-0" />

            Bạn đã kiểm tra toàn bộ tiêu chí.

          </div>
        )}

      </div>

      {/* DANH SACH NHOM TIEU CHI */}

      {expanded && (
        <>
          <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-2">

        {CHECKLIST_GROUPS.map(group => {

          // So tieu chi da kiem tra trong nhom
          const groupCompleted = group.items.filter(
            item => completedIds.includes(item.id)
          ).length;

          // Tien do cua nhom
          const groupProgress =
            group.items.length > 0
              ? Math.round(
                  groupCompleted / group.items.length * 100
                )
              : 0;

          const groupComplete =
            group.items.length > 0 &&
            groupCompleted === group.items.length;

          return (
            <fieldset
              key={group.id}
              className={`min-w-0 rounded-2xl border p-4 ${
                groupComplete
                  ? 'border-emerald-200'
                  : 'border-slate-200'
              }`}
            >

              {/* TEN NHOM */}

              <legend className="px-1 text-sm font-bold text-teal-800">

                {group.title}

                <span className="ml-2 text-xs font-medium text-slate-500">
                  {groupCompleted}/{group.items.length}
                </span>

              </legend>

              {/* TIEN DO NHOM */}

              <div
                role="progressbar"
                aria-label={`Tiến độ ${group.title}`}
                aria-valuemin={0}
                aria-valuemax={group.items.length}
                aria-valuenow={groupCompleted}
                className="mb-4 h-1.5 overflow-hidden rounded-full bg-slate-100"
              >

                <div
                  className={`h-full rounded-full transition-all duration-300 ${
                    groupComplete
                      ? 'bg-emerald-600'
                      : 'bg-teal-600'
                  }`}
                  style={{
                    width: `${groupProgress}%`
                  }}
                />

              </div>

              {/* DANH SACH CHECKBOX */}

              <div className="space-y-3">

                {group.items.map(item => {

                  const checked =
                    completedIds.includes(item.id);

                  return (
                    <label
                      key={item.id}
                      className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 transition ${
                        checked
                          ? 'border-teal-200 bg-teal-50'
                          : 'border-slate-100 hover:bg-slate-50'
                      }`}
                    >

                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleItem(item.id)}
                        className="mt-1 h-4 w-4 shrink-0 accent-teal-700"
                      />

                      <div className="min-w-0 flex-1">

                        <p className={`text-sm font-medium ${
                          checked
                            ? 'text-teal-800'
                            : 'text-slate-700'
                        }`}>

                          {item.label}

                        </p>

                        <p className="mt-1 text-xs leading-5 text-slate-500">

                          {item.description}

                        </p>

                      </div>

                      {checked && (
                        <CheckCircle2
                          aria-hidden="true"
                          className="h-4 w-4 shrink-0 text-teal-600"
                        />
                      )}

                    </label>
                  );
                })}

              </div>

            </fieldset>
          );
        })}

      </div>

      {/* THONG KE VA NUT DAT LAI */}

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">

        <div>

          <p className="text-sm font-medium text-slate-700">

            {completedCount} tiêu chí đã kiểm tra

          </p>

          <p className="mt-1 text-xs text-slate-500">

            {remainingCount} tiêu chí còn lại

          </p>

        </div>

        <button
          type="button"
          onClick={resetChecklist}
          disabled={completedCount === 0}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
        >

          <RotateCcw className="h-4 w-4" />

          Đặt lại checklist

        </button>

      </div>

          {/* LUU Y */}

          <div className="mt-4 rounded-xl bg-slate-50 p-4">

            <p className="text-xs leading-5 text-slate-500">
              Việc đánh dấu chỉ xác nhận bạn đã kiểm tra nội dung,
              không đồng nghĩa phòng đã đáp ứng yêu cầu của tiêu chí.
              Hãy cân nhắc kết quả kiểm tra thực tế trước khi quyết định
              thuê phòng hoặc đặt cọc.
            </p>

          </div>
        </>
      )}

    </section>
  );
}
