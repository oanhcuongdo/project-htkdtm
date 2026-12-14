
import { useRef, useState } from 'react';

import { Flag, CheckCircle2 } from 'lucide-react';

import ReportDialog from './ReportDialog';

import { useSession } from '../../contexts/SessionContext';
import { validateReport } from '../../utils/validateReport';
import { sendRoomReport } from '../../services/listingReportService';

export default function ReportButton({ listing }) {
  const { sessionId } = useSession();

  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [reportId, setReportId] = useState(null);

  const submittingRef = useRef(false);

  // Mo cua so bao cao
  function openDialog() {
    setError('');
    setOpen(true);
  }

  // Dong cua so bao cao
  function closeDialog() {
    if (submittingRef.current) return;

    setOpen(false);
    setError('');
  }

  // Gui bao cao
  async function handleSubmit({
    reasonId,
    description
  }) {

    // Ngan gui nhieu yeu cau dong thoi
    if (submittingRef.current || reportId !== null) {
      return;
    }

    setError('');

    // Kiem tra du lieu
    const validation = validateReport({
      factId: listing.fact_id,
      reporterSessionId: sessionId,
      reasonId,
      description
    });

    if (!validation.valid) {
      setError(validation.message);
      return;
    }

    submittingRef.current = true;
    setPending(true);

    try {
      const result = await sendRoomReport(
        validation.payload
      );

      setReportId(result.report_id);
      setOpen(false);

    } catch (error) {
      setError(
        error.message || 'Không thể gửi báo cáo.'
      );
    } finally {
      submittingRef.current = false;
      setPending(false);
    }
  }

  return (
    <div className="space-y-3">

      {/* Nut bao cao */}

      <button
        type="button"
        onClick={openDialog}
        disabled={
          !sessionId ||
          pending ||
          reportId !== null
        }
        className="inline-flex min-h-10 items-center gap-2 rounded-xl border border-red-200 bg-white px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-60"
      >

        {reportId !== null
          ? <CheckCircle2 className="h-4 w-4" />
          : <Flag className="h-4 w-4" />}

        {reportId !== null
          ? 'Đã gửi báo cáo'
          : 'Báo cáo tin đăng'}

      </button>

      {/* Trang thai phien */}

      {!sessionId && (
        <p className="text-xs text-amber-700">
          Chưa xác định được phiên người dùng.
        </p>
      )}

      {/* Thong bao thanh cong */}

      {reportId !== null && (
        <div
          role="status"
          className="rounded-xl border border-emerald-100 bg-emerald-50 p-3 text-sm text-emerald-800"
        >

          <p className="font-semibold">
            Gửi báo cáo thành công!
          </p>

          <p className="mt-1 text-xs leading-5">
            Mã báo cáo: #{reportId}.
            Quản trị viên sẽ xem xét nội dung báo cáo.
          </p>

        </div>
      )}

      {/* Modal bao cao */}

      {open && (
        <ReportDialog
          listing={listing}
          pending={pending}
          error={error}
          onClose={closeDialog}
          onSubmit={handleSubmit}
        />
      )}

    </div>
  );
}
