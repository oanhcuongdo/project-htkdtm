
import {
  useEffect,
  useId,
  useRef,
  useState
} from 'react';

import { Flag, X, LoaderCircle } from 'lucide-react';

import {
  REPORT_REASONS,
  REPORT_DESCRIPTION_MAX_LENGTH
} from '../../data/reportReasons';

export default function ReportDialog({
  listing,
  pending = false,
  error = '',
  onClose,
  onSubmit
}) {
  const dialogRef = useRef(null);
  const titleId = useId();

  const [reasonId, setReasonId] = useState('');
  const [description, setDescription] = useState('');

  // Mo modal khi component duoc tao
  useEffect(() => {
    const dialog = dialogRef.current;

    if (dialog && !dialog.open) {
      dialog.showModal();
    }

    return () => {
      if (dialog?.open) {
        dialog.close();
      }
    };
  }, []);

  // Gui du lieu ve component cha
  function handleSubmit(event) {
    event.preventDefault();

    if (pending) return;

    onSubmit({
      reasonId,
      description
    });
  }

  // Xu ly phim Escape
  function handleCancel(event) {
    event.preventDefault();

    if (!pending) {
      onClose();
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onCancel={handleCancel}
      className="fixed inset-0 m-auto max-h-[85vh] w-[92vw] max-w-lg overflow-y-auto rounded-3xl bg-white p-0 shadow-2xl backdrop:bg-black/50"
    >
      <form
        noValidate
        onSubmit={handleSubmit}
        className="p-5 sm:p-6"
      >

        {/* Tieu de */}

        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">

            <Flag className="h-5 w-5 text-red-600" />

            <h2
              id={titleId}
              className="text-lg font-bold text-slate-800"
            >
              Báo cáo tin đăng
            </h2>

          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={pending}
            aria-label="Đóng cửa sổ báo cáo"
            className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 disabled:opacity-50"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-3 text-sm leading-6 text-slate-500">
          Hãy cho chúng tôi biết vấn đề bạn phát hiện
          trong tin đăng này.
        </p>

        {/* Thong tin tin dang */}

        <div className="mt-4 rounded-xl bg-slate-50 p-3">

          <p className="text-xs text-slate-500">
            Tin đăng cần báo cáo
          </p>

          <p className="mt-1 break-words text-sm font-semibold text-teal-800">
            {listing.title || 'Phòng trọ'}
          </p>

        </div>

        {/* Lua chon ly do */}

        <fieldset disabled={pending} className="mt-5">

          <legend className="text-sm font-semibold text-slate-700">
            Lý do báo cáo
            <span className="ml-1 text-red-600">*</span>
          </legend>

          <div className="mt-3 space-y-2">

            {REPORT_REASONS.map(reason => (
              <label
                key={reason.id}
                className={`flex cursor-pointer items-start gap-3 rounded-xl border p-3 ${
                  reasonId === reason.id
                    ? 'border-teal-500 bg-teal-50'
                    : 'border-slate-200 hover:bg-slate-50'
                }`}
              >

                <input
                  type="radio"
                  name="report-reason"
                  value={reason.id}
                  checked={reasonId === reason.id}
                  onChange={() => setReasonId(reason.id)}
                  className="mt-1 h-4 w-4 shrink-0 accent-teal-700"
                  required
                />

                <span className="min-w-0">

                  <span className="block text-sm font-medium text-slate-700">
                    {reason.label}
                  </span>

                  <span className="mt-1 block text-xs leading-5 text-slate-500">
                    {reason.description}
                  </span>

                </span>

              </label>
            ))}

          </div>

        </fieldset>

        {/* Mo ta bo sung */}

        <label className="mt-5 block">

          <span className="text-sm font-semibold text-slate-700">
            Mô tả bổ sung
            {reasonId === 'other'
              ? <span className="ml-1 text-red-600">*</span>
              : ' (không bắt buộc)'}
          </span>

          <textarea
            rows={4}
            value={description}
            maxLength={REPORT_DESCRIPTION_MAX_LENGTH}
            required={reasonId === 'other'}
            disabled={pending}
            onChange={event =>
              setDescription(event.target.value)
            }
            placeholder="Mô tả vấn đề bạn phát hiện trong tin đăng..."
            className="mt-2 w-full resize-y rounded-xl border border-slate-200 p-3 text-sm outline-none focus:border-teal-600 focus:ring-2 focus:ring-teal-100"
          />

        </label>

        <p className="mt-1 text-right text-xs text-slate-500">
          {description.length}/{REPORT_DESCRIPTION_MAX_LENGTH} ký tự
        </p>

        {/* Thong bao loi */}

        {error && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-red-100 bg-red-50 p-3 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        {/* Luu y */}

        <p className="mt-4 text-xs leading-5 text-slate-500">
          Báo cáo sẽ được chuyển đến quản trị viên xem xét.
          Không nhập mật khẩu, số tài khoản hoặc thông tin
          cá nhân nhạy cảm.
        </p>

        {/* Nut thao tac */}

        <div className="mt-5 flex flex-wrap justify-end gap-3 border-t border-slate-100 pt-4">

          <button
            type="button"
            disabled={pending}
            onClick={onClose}
            className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Hủy
          </button>

          <button
            type="submit"
            disabled={pending}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-50"
          >

            {pending && (
              <LoaderCircle className="h-4 w-4 animate-spin" />
            )}

            {pending
              ? 'Đang gửi báo cáo...'
              : 'Gửi báo cáo'}

          </button>

        </div>

      </form>
    </dialog>
  );
}
