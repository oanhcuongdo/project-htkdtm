
import { Link } from 'react-router-dom';
import { Check, Plus } from 'lucide-react';

import { useCompare } from '../../contexts/CompareContext';

import {
  MAX_COMPARE_ROOMS,
  isValidCompareId
} from '../../utils/compareUtils';

export default function CompareButton({ listing, compact = false }) {
  const {
    addRoom,
    removeRoom,
    isSelected,
    count
  } = useCompare();

  const factId = listing?.fact_id;

  const selected = isSelected(factId);
  const invalid = !isValidCompareId(factId);
  const isFull = count >= MAX_COMPARE_ROOMS;

  function handleCompare() {
    if (selected) {
      removeRoom(factId);
    } else {
      addRoom(listing);
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2">

      <button
        type="button"
        onClick={handleCompare}
        disabled={invalid || (!selected && isFull)}
        aria-pressed={selected}
        className={`inline-flex items-center gap-1.5 whitespace-nowrap border font-semibold transition ${
          compact
            ? 'min-h-9 rounded-lg px-2.5 py-2 text-xs'
            : 'min-h-10 rounded-xl px-4 py-2 text-sm'
        } ${
          selected
            ? 'border-teal-200 bg-teal-50 text-teal-800'
            : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
        } disabled:cursor-not-allowed disabled:opacity-60`}
      >

        {selected
          ? <Check className="h-4 w-4 shrink-0" />
          : <Plus className="h-4 w-4 shrink-0" />}

        {invalid
          ? 'Mã phòng không hợp lệ'
          : selected
            ? 'Bỏ so sánh'
            : isFull
              ? 'Đã đủ 3 phòng'
              : 'So sánh'}

      </button>

      {!compact && count > 0 && (
        <Link
          to="/compare"
          className="text-xs font-semibold text-teal-700 hover:underline"
        >
          Xem so sánh ({count}/{MAX_COMPARE_ROOMS})
        </Link>
      )}

    </div>
  );
}
