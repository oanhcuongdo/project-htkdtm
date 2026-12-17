
import { useRef, useState } from 'react';

import {
  Flag,
  CheckCircle2
} from 'lucide-react';

import ReportDialog from './ReportDialog';

import {
  useSession
} from '../../contexts/SessionContext';

import {
  validateReport
} from '../../utils/validateReport';

import {
  sendRoomReport
} from '../../services/listingReportService';

import {
  hasReportedRoom,
  markRoomAsReported
} from '../../utils/reportHistory';

import {
  isValidCompareId
} from '../../utils/compareUtils';

export default function ReportButton({ listing }) {
  const { sessionId } = useSession();

  const factId = listing?.fact_id;

  // ==========================================
  // QUAN LY TRANG THAI
  // ==========================================

  const [open, setOpen] = useState(false);

  const [pending, setPending] = useState(false);

  const [error, setError] = useState('');

  const [reportId, setReportId] = useState(null);

  const [reported, setReported] = useState(
    () => hasReportedRoom(factId, sessionId)
  );

  const [storageWarning, setStorageWarning] =
    useState(false);

  const submittingRef = useRef(false);

  const hasSession =
    typeof sessionId === 'string' &&
    sessionId.trim() !== '' &&
    sessionId.length <= 100;

  const validRoom = isValidCompareId(factId);

  // ==========================================
  // MO CUA SO BAO CAO
  // ==========================================

  function openDialog() {
    if (
      !hasSession ||
      !validRoom ||
      submittingRef.current
    ) {
      return;
    }

    // Kiem tra lai lich su bao cao
    if (
      reported ||
      hasReportedRoom(factId, sessionId)
    ) {
      setReported(true);
      return;
    }

    setError('');
    setOpen(true);
  }

  // ==========================================
  // DONG CUA SO BAO CAO
  // ==========================================

  function closeDialog() {
    if (submittingRef.current) {
      return;
    }

    setOpen(false);
    setError('');
  }

  // ==========================================
  // GUI BAO CAO
  // ==========================================

  async function handleSubmit({
    reasonId,
    description
  }) {

    // Ngan gui dong thoi

    if (submittingRef.current || reported) {
      return;
    }

    setError('');

    // Kiem tra du lieu

    const validation = validateReport({
      factId,
      reporterSessionId: sessionId,
      reasonId,
      description
    });

    if (!validation.valid) {
      setError(validation.message);
      return;
    }

    // Kiem tra bao cao trung

    if (hasReportedRoom(factId, sessionId)) {
      setReported(true);
      setOpen(false);
      return;
    }

    // Khoa thao tac trong khi gui

    submittingRef.current = true;
    setPending(true);

    try {
      const result = await sendRoomReport(
        validation.payload
      );

      // Chi luu lich su khi API xac nhan thanh cong

      const persisted = markRoomAsReported(
        factId,
        sessionId
      );

      setStorageWarning(!persisted);
      setReportId(result.report_id);
      setReported(true);
      setOpen(false);

    } catch (error) {

      // Khong danh dau da bao cao neu chua xac nhan

      setError(
        error.message || 'Không thể gửi báo cáo.'
      );

    } finally {

      submittingRef.current = false;
      setPending(false);

    }
  }

  // ==========================================
  // GIAO DIEN
  // ==========================================

  return (
    <div className="space-y-2">

      {/* NUT BAO CAO */}

      <button
        type="button"
        onClick={openDialog}
        disabled={
          !hasSession ||
          !validRoom ||
          pending ||
          reported
        }
        className={`inline-flex min-h-10 items-center gap-2 whitespace-nowrap rounded-xl border px-4 py-2 text-sm font-semibold transition ${
          reported
            ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
            : 'border-red-200 bg-white text-red-700 hover:bg-red-50'
        } disabled:cursor-not-allowed disabled:opacity-70`}
      >

        {reported
          ? <CheckCircle2 className="h-4 w-4" />
          : <Flag className="h-4 w-4" />}

        {reported
          ? 'Đã báo cáo tin đăng'
          : 'Báo cáo tin đăng'}

      </button>

      {/* KIEM TRA PHIEN */}

      {!hasSession && (
        <p className="text-xs text-amber-700">
          Không xác định được phiên người dùng.
          Vui lòng tải lại trang.
        </p>
      )}

      {!validRoom && (
        <p className="text-xs text-amber-700">
          Mã phòng trọ không hợp lệ.
        </p>
      )}

      {/* THONG BAO GUI THANH CONG */}

      {reported && reportId !== null && (
        <div
          role="status"
          className="rounded-xl border border-emerald-100 bg-emerald-50 p-3"
        >

          <div className="flex items-center gap-2 text-sm font-semibold text-emerald-800">

            <CheckCircle2 className="h-4 w-4 shrink-0" />

            Gửi báo cáo thành công!

          </div>

          <p className="mt-2 text-xs text-emerald-700">
            Mã báo cáo: #{reportId}
          </p>

          <p className="mt-1 text-xs leading-5 text-emerald-700">
            Báo cáo đang chờ quản trị viên xem xét.
            Cảm ơn bạn đã đóng góp vào việc nâng cao
            chất lượng dữ liệu của hệ thống.
          </p>

        </div>
      )}

      {/* DA BAO CAO TRUOC DO */}

      {reported && reportId === null && (
        <p
          role="status"
          className="text-xs leading-5 text-slate-500"
        >
          Bạn đã gửi báo cáo cho tin đăng này
          trong phiên trình duyệt hiện tại.
        </p>
      )}

      {/* CANH BAO LOCAL STORAGE */}

      {storageWarning && (
        <p className="text-xs leading-5 text-amber-700">
          Báo cáo đã được gửi thành công nhưng không thể
          lưu lịch sử trên trình duyệt.
          Trạng thái hạn chế gửi lại có thể bị mất
          khi tải lại trang.
        </p>
      )}

      {/* CUA SO BAO CAO */}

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
