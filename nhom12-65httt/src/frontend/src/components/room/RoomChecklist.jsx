
import { useState } from 'react';
import { ClipboardCheck } from 'lucide-react';

import {
  CHECKLIST_GROUPS
} from '../../data/roomChecklist';

export default function RoomChecklist({ factId }) {

  // Danh sach ID cac tieu chi da kiem tra
  const [completedIds, setCompletedIds] = useState([]);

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
