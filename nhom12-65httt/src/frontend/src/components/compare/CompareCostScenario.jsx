
import { useState } from 'react';

import {
  REFERENCE_USAGE,
  readAmount,
  calculateMonthlyCost
} from '../../utils/calculateCost';

import { getBestValue } from '../../utils/compareUtils';
import { formatExactVND } from '../../utils/formatters';

const INITIAL_FEES = {
  electricityMode: 'usage',
  electricityRate: '',
  waterMode: 'usage',
  waterRate: '',
  service: '',
  internet: '',
  parking: '',
  other: ''
};

const EXTRA_FIELDS = [
  ['service', 'Phí dịch vụ'],
  ['internet', 'Internet'],
  ['parking', 'Gửi xe'],
  ['other', 'Chi phí khác']
];

function NumberField({
  label,
  value,
  onChange,
  integer = false
}) {
  const parsed = readAmount(value);

  const invalid =
    value !== '' &&
    (
      parsed === null ||
      (
        integer &&
        (parsed < 1 || !Number.isSafeInteger(parsed))
      )
    );

  return (
    <label className="block">

      <span className="mb-1 block text-xs font-medium text-slate-600">
        {label}
      </span>

      <input
        type="number"
        min={integer ? 1 : 0}
        max={Number.MAX_SAFE_INTEGER}
        step={integer ? 1 : 'any'}
        value={value}
        aria-invalid={invalid}
        placeholder="Chưa xác định"
        onChange={event => onChange(event.target.value)}
        className={`w-full rounded-xl border px-3 py-2 text-sm outline-none ${
          invalid
            ? 'border-red-500'
            : 'border-slate-200 focus:border-teal-600'
        }`}
      />

      {invalid && (
        <span className="mt-1 block text-xs text-red-600">
          {integer
            ? 'Nhập số nguyên dương hợp lệ.'
            : 'Nhập số không âm hợp lệ.'}
        </span>
      )}

    </label>
  );
}

function referenceFee(value) {
  if (!Number.isFinite(value) || value < 0) {
    return 'Chưa cập nhật';
  }

  return value === 0
    ? '0 đ - cần xác nhận'
    : formatExactVND(value);
}

export default function CompareCostScenario({ rooms }) {
  const [usage, setUsage] = useState({
    electricity: String(REFERENCE_USAGE.electricity),
    water: String(REFERENCE_USAGE.water),
    people: '1'
  });

  const [fees, setFees] = useState({});

  function updateUsage(key, value) {
    setUsage(previous => ({
      ...previous,
      [key]: value
    }));
  }

  function updateFee(id, key, value) {
    setFees(previous => ({
      ...previous,
      [id]: {
        ...INITIAL_FEES,
        ...previous[id],
        [key]: value
      }
    }));
  }

  function changeMode(id, utility, mode) {
    setFees(previous => ({
      ...previous,
      [id]: {
        ...INITIAL_FEES,
        ...previous[id],
        [`${utility}Mode`]: mode,
        [`${utility}Rate`]: ''
      }
    }));
  }

  // Tinh chi phi cua tung phong
  const scenarios = rooms.map(room => {
    const roomFees = {
      ...INITIAL_FEES,
      ...fees[room.fact_id]
    };

    const result = calculateMonthlyCost({
      ...roomFees,

      rent:
        Number.isFinite(room.price) && room.price > 0
          ? room.price
          : '',

      electricityUsage: usage.electricity,

      waterUsage:
        roomFees.waterMode === 'person'
          ? usage.people
          : usage.water
    });

    return {
      room,
      roomFees,
      result
    };
  });

  // Tim phong co chi phi thap nhat
  const bestCost = getBestValue(
    scenarios.map(item => item.result.total),
    'min'
  );

  return (
    <section className="rounded-3xl border border-teal-100 bg-white p-5 sm:p-6">

      <h2 className="text-lg font-bold text-[#134E4A]">
        So sánh chi phí cá nhân hóa
      </h2>

      <p className="mt-2 text-sm leading-6 text-slate-500">
        Áp dụng cùng mức sử dụng điện, nước và số người
        để dự toán chi phí của các phòng đang so sánh.
      </p>

      {/* Muc tieu thu chung */}

      <div className="mt-5 grid grid-cols-1 gap-4 rounded-2xl bg-teal-50 p-4 sm:grid-cols-3">

        <NumberField
          label="Điện sử dụng (kWh/tháng)"
          value={usage.electricity}
          onChange={value => updateUsage('electricity', value)}
        />

        <NumberField
          label="Nước sử dụng (m³/tháng)"
          value={usage.water}
          onChange={value => updateUsage('water', value)}
        />

        <NumberField
          label="Số người"
          value={usage.people}
          integer
          onChange={value => updateUsage('people', value)}
        />

      </div>

      <p className="mt-3 text-xs text-slate-500">
        Mặc định tham khảo: 70 kWh điện,
        3 m³ nước và một người sử dụng.
      </p>

      {/* Chi phi rieng cua tung phong */}

      <div className={`mt-5 grid grid-cols-1 gap-4 ${
        rooms.length === 3
          ? 'lg:grid-cols-3'
          : 'lg:grid-cols-2'
      }`}>

        {scenarios.map(({ room, roomFees, result }) => {

          const isBest =
            bestCost !== null &&
            result.total === bestCost;

          return (
            <div
              key={room.fact_id}
              className={`min-w-0 rounded-2xl border p-4 ${
                isBest
                  ? 'border-emerald-400 bg-emerald-50/30'
                  : 'border-slate-200'
              }`}
            >

              <h3 className="break-words font-bold text-teal-800">
                {room.title || 'Phòng trọ'}
              </h3>

              <p className="mt-2 text-sm font-semibold">
                Giá thuê: {
                  Number.isFinite(room.price) && room.price > 0
                    ? formatExactVND(room.price)
                    : 'Chưa cập nhật'
                }
              </p>

              {/* Gia tham khao tu API */}

              <div className="mt-3 space-y-1 rounded-xl bg-amber-50 p-3 text-xs text-amber-900">

                <p>
                  Điện: {referenceFee(room.electricity_cost)}
                </p>

                <p>
                  Nước: {referenceFee(room.water_cost)}
                </p>

                <p>
                  Dịch vụ: {referenceFee(room.service_cost)}
                </p>

                <p>
                  Cần xác nhận đơn vị và mức phí thực tế.
                </p>

              </div>

              <div className="mt-4 space-y-4">

                {/* Tinh tien dien */}

                <label className="block">

                  <span className="mb-1 block text-xs font-medium">
                    Phương thức tính điện
                  </span>

                  <select
                    value={roomFees.electricityMode}
                    onChange={event =>
                      changeMode(
                        room.fact_id,
                        'electricity',
                        event.target.value
                      )
                    }
                    className="w-full rounded-xl border border-slate-200 p-2 text-sm"
                  >
                    <option value="usage">
                      Theo kWh
                    </option>

                    <option value="monthly">
                      Cố định theo tháng
                    </option>
                  </select>

                </label>

                <NumberField
                  label={
                    roomFees.electricityMode === 'usage'
                      ? 'Đơn giá điện (đ/kWh)'
                      : 'Tiền điện cố định (đ/tháng)'
                  }
                  value={roomFees.electricityRate}
                  onChange={value =>
                    updateFee(
                      room.fact_id,
                      'electricityRate',
                      value
                    )
                  }
                />

                {/* Tinh tien nuoc */}

                <label className="block">

                  <span className="mb-1 block text-xs font-medium">
                    Phương thức tính nước
                  </span>

                  <select
                    value={roomFees.waterMode}
                    onChange={event =>
                      changeMode(
                        room.fact_id,
                        'water',
                        event.target.value
                      )
                    }
                    className="w-full rounded-xl border border-slate-200 p-2 text-sm"
                  >
                    <option value="usage">
                      Theo m³
                    </option>

                    <option value="person">
                      Theo số người
                    </option>

                    <option value="monthly">
                      Cố định theo tháng
                    </option>
                  </select>

                </label>

                <NumberField
                  label={
                    roomFees.waterMode === 'usage'
                      ? 'Đơn giá nước (đ/m³)'
                      : roomFees.waterMode === 'person'
                        ? 'Đơn giá (đ/người/tháng)'
                        : 'Tiền nước cố định (đ/tháng)'
                  }
                  value={roomFees.waterRate}
                  onChange={value =>
                    updateFee(
                      room.fact_id,
                      'waterRate',
                      value
                    )
                  }
                />

                {/* Cac khoan phi khac */}

                {EXTRA_FIELDS.map(([key, label]) => (
                  <NumberField
                    key={key}
                    label={`${label} (đ/tháng)`}
                    value={roomFees[key]}
                    onChange={value =>
                      updateFee(
                        room.fact_id,
                        key,
                        value
                      )
                    }
                  />
                ))}

              </div>

              {/* Ket qua du toan */}

              <div className="mt-5 rounded-xl bg-slate-50 p-4">

                <dl className="space-y-2">

                  {result.items.map(item => (
                    <div
                      key={item.id}
                      className="flex flex-wrap justify-between gap-2 text-xs"
                    >
                      <dt className="text-slate-500">
                        {item.label}
                      </dt>

                      <dd className="font-medium">
                        {item.amount === null
                          ? 'Chưa rõ'
                          : formatExactVND(item.amount)}
                      </dd>
                    </div>
                  ))}

                </dl>

                <div className="mt-4 border-t border-slate-200 pt-3">

                  <p className="text-xs text-slate-500">
                    Tổng chi phí hàng tháng
                  </p>

                  <p className="mt-1 break-words text-xl font-bold text-teal-800">
                    {result.total === null
                      ? 'Chưa đủ dữ liệu'
                      : formatExactVND(result.total)}
                  </p>

                  {result.incomplete.length > 0 && (
                    <p className="mt-2 text-xs text-amber-700">
                      Cần bổ sung hoặc kiểm tra:
                      {' '}{result.incomplete.join(', ')}
                    </p>
                  )}

                  {result.subtotal === null && (
                    <p className="mt-2 text-xs text-red-600">
                      Chi phí vượt giới hạn tính toán.
                    </p>
                  )}

                  {isBest && (
                    <p className="mt-3 rounded-lg bg-emerald-100 p-2 text-xs font-semibold text-emerald-800">
                      Chi phí thấp nhất trong kịch bản hiện tại
                    </p>
                  )}

                </div>

              </div>

            </div>
          );
        })}

      </div>

      <p className="mt-4 text-xs leading-5 text-slate-500">
        Nhập 0 đối với các khoản đã xác nhận không phát sinh
        hoặc đã được bao gồm trong phí dịch vụ.
        Không tự động suy đoán đơn vị điện nước từ dữ liệu API.
      </p>

    </section>
  );
}
