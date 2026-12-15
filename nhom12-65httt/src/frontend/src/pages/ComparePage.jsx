
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { X, Trash2 } from 'lucide-react';

import { useCompare } from '../contexts/CompareContext';
import { fetchComparedListings } from '../services/listingService';

import {
  MAX_COMPARE_ROOMS,
  normalizeRoomId,
  validateCompareIds,
  getBestValue
} from '../utils/compareUtils';

import { formatExactVND } from '../utils/formatters';

import CompareCostScenario from '../components/compare/CompareCostScenario';

// Kiem tra gia tri duong
const positive = value =>
  Number.isFinite(value) && value > 0
    ? value
    : null;

// Kiem tra diem tu 0 den 100
const score = value =>
  Number.isFinite(value) &&
  value >= 0 &&
  value <= 100
    ? value
    : null;

// Dinh dang tien phi
const fee = value =>
  positive(value) !== null
    ? formatExactVND(value)
    : value === 0
      ? '0 đ - cần xác nhận'
      : 'Chưa cập nhật';

// Hien thi tien nghi
const amenity = value =>
  value === true
    ? 'Có'
    : 'Chưa xác nhận';

// Tinh don gia theo dien tich
function pricePerM2(room) {
  return positive(room.price_per_m2) ??
    (
      positive(room.price) !== null &&
      positive(room.area) !== null
        ? room.price / room.area
        : null
    );
}

// Danh sach tieu chi so sanh
const ROWS = [
  {
    label: 'Giá thuê',
    value: room => positive(room.price),
    format: value => formatExactVND(value) + '/tháng',
    best: 'min'
  },
  {
    label: 'Diện tích',
    value: room => positive(room.area),
    format: value => `${value} m²`,
    best: 'max'
  },
  {
    label: 'Đơn giá/m²',
    value: pricePerM2,
    format: value => formatExactVND(value) + '/m²',
    best: 'min'
  },
  {
    label: 'Tổng chi phí ETL',
    value: room => positive(room.estimated_total_cost),
    format: value => formatExactVND(value) + '/tháng',
    best: 'min'
  },
  {
    label: 'Địa chỉ',
    value: room =>
      [room.street, room.ward, room.district]
        .filter(Boolean)
        .join(', ') || null
  },
  {
    label: 'Loại phòng',
    value: room => room.type_name || null
  },
  {
    label: 'Trạng thái phòng',
    value: room => {
      const unavailable = [
        'da_thue',
        'het_phong',
        'het_han',
        'da_go',
        'ngung_dang',
        'ngung'
      ];

      if (
        room.is_active === false ||
        unavailable.includes(room.room_status)
      ) {
        return 'Không còn khả dụng';
      }

      return room.room_status === 'con_trong' &&
        room.is_active === true
          ? 'Còn phòng'
          : 'Chưa xác nhận';
    }
  },
  {
    label: 'Tiền đặt cọc',
    value: room => fee(room.deposit_amount)
  },
  {
    label: 'Chi phí điện',
    value: room => fee(room.electricity_cost)
  },
  {
    label: 'Chi phí nước',
    value: room => fee(room.water_cost)
  },
  {
    label: 'Phí dịch vụ',
    value: room => fee(room.service_cost)
  },
  {
    label: 'Điều hòa',
    value: room => amenity(room.has_air_conditioner)
  },
  {
    label: 'Bình nóng lạnh',
    value: room => amenity(room.has_water_heater)
  },
  {
    label: 'Máy giặt',
    value: room => amenity(room.has_washing_machine)
  },
  {
    label: 'WC riêng',
    value: room => amenity(room.has_private_bathroom)
  },
  {
    label: 'Thang máy',
    value: room => amenity(room.has_elevator)
  },
  {
    label: 'Giờ giấc tự do',
    value: room => amenity(room.has_flexible_hours)
  },
  {
    label: 'Tủ lạnh',
    value: room => amenity(room.has_refrigerator)
  },
  {
    label: 'Nhà bếp',
    value: room => amenity(room.has_kitchen)
  },
  {
    label: 'Ban công',
    value: room => amenity(room.has_balcony)
  },
  {
    label: 'Chỗ để xe',
    value: room => amenity(room.has_parking)
  },
  {
    label: 'An ninh',
    value: room => amenity(room.has_security)
  },
  {
    label: 'Gác lửng',
    value: room => amenity(room.has_mezzanine)
  },
  {
    label: 'Độ đầy đủ thông tin',
    value: room => score(room.completeness_score),
    format: value => `${value}/100`
  },
  {
    label: 'Điểm rủi ro',
    value: room => score(room.risk_score),
    format: value => `${value}/100`
  },
  {
    label: 'Điểm tin cậy người đăng',
    value: room =>
      Number.isFinite(room.landlord_trust_score) &&
      room.landlord_trust_score >= 0
        ? room.landlord_trust_score
        : null
  },
  {
    label: 'Xác minh người đăng',
    value: room =>
      room.is_verified_seller === true
        ? 'Đã xác minh'
        : 'Chưa xác minh'
  }
];

// Goi API va sap xep dung thu tu
async function getComparedRooms(ids) {
  const validation = validateCompareIds(ids);

  if (!validation.valid) {
    throw new Error(validation.message);
  }

  const normalized = ids.map(normalizeRoomId);

  const data = await fetchComparedListings(normalized);

  if (!Array.isArray(data?.items)) {
    throw new Error('Dữ liệu so sánh không hợp lệ.');
  }

  const roomMap = new Map(
    data.items
      .filter(room => room?.fact_id)
      .map(room => [
        normalizeRoomId(room.fact_id),
        room
      ])
  );

  const rooms = normalized
    .map(id => roomMap.get(id))
    .filter(Boolean);

  const missingIds = normalized.filter(
    id => !roomMap.has(id)
  );

  return {
    rooms,
    missingIds
  };
}

const ROW_GROUPS = [
  { id: 'all', label: 'Tất cả tiêu chí' },
  { id: 'overview', label: 'Tổng quan & Chi phí' },
  { id: 'amenities', label: 'Tiện nghi' },
  { id: 'trust', label: 'An toàn & Chủ trọ' },
];

function getRowGroup(label) {
  if (['Độ đầy đủ thông tin', 'Điểm rủi ro', 'Điểm tin cậy người đăng', 'Xác minh người đăng'].includes(label)) {
    return 'trust';
  }
  if (['Điều hòa', 'Bình nóng lạnh', 'Máy giặt', 'WC riêng', 'Thang máy', 'Giờ giấc tự do', 'Tủ lạnh', 'Nhà bếp', 'Ban công', 'Chỗ để xe', 'An ninh', 'Gác lửng'].includes(label)) {
    return 'amenities';
  }
  return 'overview';
}

// Bang so sanh chi tiet
function CompareTable({ rooms }) {
  const [group, setGroup] = useState('all');
  const visibleRows = group === 'all'
    ? ROWS
    : ROWS.filter(row => getRowGroup(row.label) === group);

  return (
    <section className="rounded-3xl border border-slate-200 bg-white p-4 sm:p-6">

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-bold text-[#134E4A]">
          Bảng so sánh chi tiết ({visibleRows.length} tiêu chí)
        </h2>

        <div className="flex flex-wrap gap-1.5">
          {ROW_GROUPS.map(item => (
            <button
              key={item.id}
              type="button"
              onClick={() => setGroup(item.id)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                group === item.id
                  ? 'bg-[#0F766E] text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-teal-50 hover:text-[#134E4A]'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 overflow-x-auto rounded-2xl border border-slate-100">

        <table className="w-full min-w-[650px] border-collapse text-sm">

          <thead>
            <tr className="bg-teal-50">

              <th scope="col" className="sticky left-0 z-10 w-44 bg-teal-50 p-3.5 text-left font-bold text-[#134E4A]">
                Tiêu chí
              </th>

              {rooms.map(room => (
                <th
                  key={room.fact_id}
                  scope="col"
                  className="min-w-44 p-3.5 text-left align-top"
                >

                  {room.images?.[0] && (
                    <img
                      src={room.images[0]}
                      alt={room.title || 'Phòng trọ'}
                      loading="lazy"
                      onError={event => {
                        event.currentTarget.hidden = true;
                      }}
                      className="mb-2.5 h-24 w-full rounded-xl object-cover"
                    />
                  )}

                  <Link
                    to={`/listings/${room.fact_id}`}
                    className="line-clamp-2 text-sm font-bold text-teal-800 hover:underline"
                  >
                    {room.title || 'Phòng trọ'}
                  </Link>

                </th>
              ))}

            </tr>
          </thead>

          <tbody>

            {visibleRows.map(row => {

              const values = rooms.map(row.value);

              const bestValue = getBestValue(
                values,
                row.best
              );

              return (
                <tr
                  key={row.label}
                  className="border-b border-slate-100 last:border-b-0"
                >

                  <th
                    scope="row"
                    className="sticky left-0 z-10 bg-slate-50 p-3.5 text-left font-medium text-slate-700"
                  >
                    {row.label}
                  </th>

                  {rooms.map((room, index) => {

                    const value = values[index];

                    const isBest =
                      bestValue !== null &&
                      value === bestValue;

                    const text =
                      value === null ||
                      value === undefined
                        ? 'Chưa cập nhật'
                        : row.format
                          ? row.format(value)
                          : value;

                    return (
                      <td
                        key={room.fact_id}
                        className={`p-3.5 ${
                          isBest
                            ? 'bg-emerald-50 font-bold text-emerald-800'
                            : 'text-slate-700'
                        }`}
                      >

                        {text}

                        {isBest && (
                          <span className="mt-1 block text-[10px] font-semibold">
                            Nổi trội
                          </span>
                        )}

                      </td>
                    );
                  })}

                </tr>
              );
            })}

          </tbody>

        </table>

      </div>

      <div className="mt-4 space-y-2 text-xs leading-5 text-slate-500">

        <p>
          Màu xanh thể hiện giá trị nổi trội của từng
          tiêu chí giữa các phòng đang hiển thị.
        </p>

        <p>
          Chi phí điện nước cần xác nhận đơn vị.
          Điểm đánh giá và tổng chi phí ETL chỉ mang
          tính tham khảo.
        </p>

      </div>

    </section>
  );
}

// Trang so sanh
export function ComparePage() {
  const {
    selectedRooms,
    removeRoom,
    clearRooms,
    count
  } = useCompare();

  const ids = selectedRooms.map(
    room => room.fact_id
  );

  const validation = validateCompareIds(ids);

  const comparison = useQuery({
    queryKey: ['compare-listings', ids],
    queryFn: () => getComparedRooms(ids),
    enabled: validation.valid,
    retry: false,
    staleTime: 30_000
  });

  const [activeTab, setActiveTab] = useState('all');
  const rooms = comparison.data?.rooms || [];
  const missingIds = comparison.data?.missingIds || [];

  return (
    <div className="space-y-5">

      {/* Tieu de */}

      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-[#134E4A]">
            So sánh phòng trọ
          </h1>

          <p className="mt-1 text-sm text-slate-500">
            So sánh từ 2 đến 3 phòng để lựa chọn nơi ở phù hợp với nhu cầu và ngân sách.
          </p>
        </div>

        <Link
          to="/"
          className="inline-flex min-h-10 items-center rounded-xl border border-teal-200 bg-white px-4 py-2 text-xs font-semibold text-teal-800 hover:bg-teal-50 sm:text-sm"
        >
          + Tiếp tục tìm phòng
        </Link>
      </div>

      {/* Danh sach da chon */}

      <section className="rounded-3xl border border-teal-100 bg-white p-4 sm:p-5">

        <div className="flex flex-wrap items-center justify-between gap-3">

          <h2 className="font-bold text-teal-900">
            Danh sách đã chọn ({count}/{MAX_COMPARE_ROOMS})
          </h2>

          {count > 0 && (
            <button
              type="button"
              onClick={clearRooms}
              className="flex items-center gap-1.5 text-xs font-semibold text-red-600 hover:underline sm:text-sm"
            >
              <Trash2 className="h-4 w-4" />
              Xóa tất cả
            </button>
          )}

        </div>

        {count === 0 ? (
          <p className="mt-3 text-sm text-slate-500">
            Bạn chưa chọn phòng nào. Hãy bấm “So sánh” trên thẻ phòng ở Trang chủ hoặc Chi tiết phòng.
          </p>
        ) : (
          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">

            {selectedRooms.map(room => (
              <div
                key={room.fact_id}
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 p-3.5"
              >

                <div className="min-w-0">

                  <Link
                    to={`/listings/${room.fact_id}`}
                    className="line-clamp-2 text-sm font-semibold text-teal-800 hover:underline"
                  >
                    {room.title || 'Phòng trọ'}
                  </Link>

                  <p className="mt-1.5 text-xs font-medium text-slate-600 sm:text-sm">
                    {positive(room.price) !== null
                      ? formatExactVND(room.price) + '/tháng'
                      : 'Chưa rõ giá thuê'}
                  </p>

                </div>

                <button
                  type="button"
                  onClick={() => removeRoom(room.fact_id)}
                  aria-label={`Bỏ chọn ${room.title || 'phòng trọ'}`}
                  className="shrink-0 rounded-lg p-1.5 text-slate-500 hover:bg-red-50 hover:text-red-600"
                >
                  <X className="h-4 w-4" />
                </button>

              </div>
            ))}

          </div>
        )}

      </section>

      {/* Thong bao validation */}

      {!validation.valid && (
        <p
          role="status"
          className="rounded-xl bg-amber-50 p-4 text-sm text-amber-800"
        >
          {validation.message}
        </p>
      )}

      {/* Trang thai dang tai */}

      {validation.valid && comparison.isLoading && (
        <div className="rounded-2xl bg-white p-8 text-center text-sm text-slate-500">
          Đang tải dữ liệu so sánh...
        </div>
      )}

      {/* Trang thai loi */}

      {validation.valid && comparison.isError && (
        <div className="rounded-2xl border border-red-100 bg-red-50 p-5">

          <p className="text-sm text-red-700">
            Không tải được dữ liệu so sánh từ hệ thống.
            Vui lòng kiểm tra kết nối và thử lại.
          </p>

          <button
            type="button"
            onClick={() => comparison.refetch()}
            disabled={comparison.isFetching}
            className="mt-3 rounded-lg bg-white px-4 py-2 text-sm font-semibold text-red-700 disabled:opacity-50"
          >
            {comparison.isFetching
              ? 'Đang tải...'
              : 'Thử lại'}
          </button>

        </div>
      )}

      {/* Ket qua tu API */}

      {validation.valid && comparison.isSuccess && (
        <>

          {missingIds.length > 0 && (
            <p className="rounded-xl bg-amber-50 p-4 text-sm text-amber-800">
              Có {missingIds.length} phòng không được
              hệ thống trả về. Kết quả chỉ áp dụng cho
              các phòng có dữ liệu.
            </p>
          )}

          {rooms.length >= 2 ? (
            <>
              <div className="flex flex-wrap gap-2">
                {[
                  { id: 'all', label: 'Xem tất cả' },
                  { id: 'table', label: 'Bảng tiêu chí' },
                  { id: 'cost', label: 'Chi phí cá nhân hóa' },
                ].map(tab => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`min-h-9 rounded-xl border px-3.5 py-1.5 text-xs font-semibold transition sm:text-sm ${
                      activeTab === tab.id
                        ? 'border-[#0F766E] bg-[#0F766E] text-white'
                        : 'border-slate-200 bg-white text-slate-700 hover:bg-teal-50'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              {(activeTab === 'all' || activeTab === 'table') && (
                <CompareTable rooms={rooms} />
              )}

              {(activeTab === 'all' || activeTab === 'cost') && (
                <CompareCostScenario
                  key={JSON.stringify(rooms.map(room => room.fact_id))}
                  rooms={rooms}
                />
              )}
            </>
          ) : (
            <p className="rounded-xl bg-white p-4 text-sm text-slate-500">
              Không đủ dữ liệu của hai phòng để so sánh.
            </p>
          )}

        </>
      )}

    </div>
  );
}
