
import { useState, useEffect } from 'react';
import { ClipboardCheck } from 'lucide-react';

import {
  CHECKLIST_GROUPS,
  CHECKLIST_ITEMS
} from '../../data/roomChecklist';


const STORAGE_PREFIX = 'smartrent_room_checklist_v1:';

const VALID_ITEM_IDS = new Set(
  CHECKLIST_ITEMS.map(item => item.id)
);

// Doc trang thai checklist da luu
function loadChecklist(storageKey) {
  if (!storageKey) return [];

  try {
    const saved = localStorage.getItem(storageKey);

    if (!saved) return [];

    const parsed = JSON.parse(saved);

    if (!Array.isArray(parsed)) {
      return [];
    }

    return [
      ...new Set(
        parsed.filter(id => VALID_ITEM_IDS.has(id))
      )
    ];
  } catch {
    return [];
  }
}


export default function RoomChecklist({ factId }) {

  // Danh sach ID cac tieu chi da kiem tra

    const storageKey =
    typeof factId === 'string' && factId.trim()
        ? STORAGE_PREFIX + factId.trim().toLowerCase()
        : null;

    const [completedIds, setCompletedIds] = useState(
    () => loadChecklist(storageKey)
    );

    const [storageError, setStorageError] = useState(false);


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



  // Cap nhat trang thai mot tieu chi
  function toggleItem(itemId) {
    setCompletedIds(previous =>
      previous.includes(itemId)
        ? previous.filter(id => id !== itemId)
        : [...previous, itemId]
    );
  }

  return (
    <section className="rounded-3xl border border-teal-100 bg-white p-5 sm:p-6">

      {/* Tieu de */}

      <div className="flex items-center gap-3">

        <ClipboardCheck className="h-6 w-6 shrink-0 text-teal-700" />

        <h2 className="text-lg font-bold text-[#134E4A]">
          Checklist đi xem phòng
        </h2>

      </div>

      <p className="mt-3 text-sm leading-6 text-slate-500">
        Đánh dấu những nội dung bạn đã kiểm tra trực tiếp
        trước khi quyết định thuê phòng.
      </p>


    <p
    role="status"
    className={`mt-3 text-xs ${
        storageError
        ? 'text-amber-700'
        : 'text-teal-700'
    }`}
    >
    {storageError
        ? 'Không thể lưu checklist. Trạng thái có thể bị mất khi tải lại trang.'
        : 'Checklist được lưu tự động trên trình duyệt này.'}
    </p>


      {/* Danh sach nhom tieu chi */}

      <div className="mt-5 grid grid-cols-1 gap-4 lg:grid-cols-2">

        {CHECKLIST_GROUPS.map(group => (
          <fieldset
            key={group.id}
            className="min-w-0 rounded-2xl border border-slate-200 p-4"
          >

            <legend className="px-1 text-sm font-bold text-teal-800">
              {group.title}
            </legend>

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

                    <div className="min-w-0">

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

                  </label>
                );
              })}

            </div>

          </fieldset>
        ))}

      </div>

      <p className="mt-4 text-xs leading-5 text-slate-500">
        Việc đánh dấu chỉ xác nhận bạn đã kiểm tra nội dung,
        không có nghĩa phòng đã đáp ứng yêu cầu của tiêu chí.
      </p>

    </section>
  );
}
