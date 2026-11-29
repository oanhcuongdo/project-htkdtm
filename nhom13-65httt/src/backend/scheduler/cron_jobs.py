import logging
import os
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import text

from ai_service.anomaly_detection import AnomalyDetectionService
from ai_service.forecasting import CashflowForecaster
from api.dependencies import get_db_session
from etl_pipeline.pipeline_runner import ETLPipelineRunner
from ingestion.email_collector.imap_client import IMAPEmailCollector
from ingestion.statement_parser import StatementPDFParser, StatementTabularParser
from notification import WeeklyReportAgent

logger = logging.getLogger(__name__)

WATCH_FOLDER = "/app/watch_statements"
scheduler = BackgroundScheduler()


def job_poll_emails():
    """Tác vụ định kỳ mỗi 15 phút: quét email biến động số dư và đẩy vào Kho dữ liệu."""
    collector = IMAPEmailCollector()
    if not collector.is_configured():
        return
    dtos = collector.collect_and_stage()
    if dtos:
        runner = ETLPipelineRunner()
        summary = runner.run(dtos, pipeline_name="Scheduled_Email_Collector")
        logger.info(f"Email job hoàn thành: {summary}")


def scan_watch_folder(force_rescan: bool = False) -> dict:
    """Quét thư mục watch_statements tìm các file sao kê mới chưa được nạp."""
    if not os.path.isdir(WATCH_FOLDER):
        return {"scanned_files": 0, "details": []}

    with get_db_session() as db:
        rows = db.execute(text("SELECT DISTINCT file_name FROM stg_raw_statements")).fetchall()
        already_processed = {r[0] for r in rows}

    tabular_parser = StatementTabularParser()
    pdf_parser = StatementPDFParser()
    runner = ETLPipelineRunner()
    details = []

    for fname in sorted(os.listdir(WATCH_FOLDER)):
        ext = os.path.splitext(fname)[1].lower()
        if ext not in (".xlsx", ".xls", ".csv", ".pdf"):
            continue
        if not force_rescan and fname in already_processed:
            continue

        fpath = os.path.join(WATCH_FOLDER, fname)
        if ext == ".pdf":
            dtos = pdf_parser.parse_file(fpath)
        else:
            dtos = tabular_parser.parse_file(fpath)

        summary = runner.run(dtos, pipeline_name=f"WatchFolder_{fname}")
        details.append({"file_name": fname, "summary": summary})

    return {"scanned_files": len(details), "details": details}


def job_daily_ai_refresh():
    """Tác vụ hằng ngày: chạy lại Phát hiện giao dịch bất thường và Dự báo dòng tiền 30 ngày riêng theo từng user_id."""
    try:
        with get_db_session() as db:
            user_rows = db.execute(
                text("SELECT user_id FROM users WHERE is_active = TRUE ORDER BY user_id")
            ).fetchall()

        total_anomalies = 0
        forecasted_users = 0
        for (uid,) in user_rows:
            uid_int = int(uid)
            try:
                anom_res = AnomalyDetectionService().detect_and_update_db(user_id=uid_int, persist=True)
                total_anomalies += int(anom_res.get("anomalies_detected", 0))
            except Exception as exc:
                logger.error(f"Lỗi anomaly user_id={uid_int} trong job_daily_ai_refresh: {exc}")

            try:
                fc_res = CashflowForecaster().run_forecast(user_id=uid_int, horizon_days=30, persist=True)
                if fc_res.get("status") != "insufficient_data":
                    forecasted_users += 1
            except Exception as exc:
                logger.error(f"Lỗi forecast user_id={uid_int} trong job_daily_ai_refresh: {exc}")

        logger.info(
            f"Daily AI refresh hoàn thành: {total_anomalies} anomalies, "
            f"forecasted {forecasted_users}/{len(user_rows)} users"
        )
    except Exception as exc:
        logger.error(f"Lỗi khi chạy job_daily_ai_refresh: {exc}")


def job_weekly_report():
    """Tác vụ hằng tuần (Chủ nhật 20:00): tổng hợp bản tin tài chính riêng theo từng user active (fail-closed khi chưa có kênh nhận riêng)."""
    try:
        with get_db_session() as db:
            user_rows = db.execute(
                text("SELECT user_id FROM users WHERE is_active = TRUE ORDER BY user_id")
            ).fetchall()

        processed = 0
        for (uid,) in user_rows:
            uid_int = int(uid)
            try:
                res = WeeklyReportAgent.send_weekly_report(user_id=uid_int)
                processed += 1
                logger.info(f"Weekly report user_id={uid_int}: mode={res.get('delivery', {}).get('mode')}")
            except Exception as exc:
                logger.error(f"Lỗi weekly report user_id={uid_int}: {exc}")

        logger.info(f"Weekly report job hoàn thành cho {processed}/{len(user_rows)} users.")
    except Exception as exc:
        logger.error(f"Lỗi khi chạy job_weekly_report: {exc}")


def start_scheduler():
    if not scheduler.running:
        scheduler.add_job(job_poll_emails, "interval", minutes=15, id="email_poll_job", replace_existing=True)
        scheduler.add_job(scan_watch_folder, "interval", minutes=5, id="watch_folder_job", replace_existing=True)
        scheduler.add_job(job_daily_ai_refresh, "cron", hour=2, minute=0, id="daily_ai_job", replace_existing=True)
        scheduler.add_job(job_weekly_report, "cron", day_of_week="sun", hour=20, minute=0, id="weekly_report_job", replace_existing=True)
        scheduler.start()
        logger.info("APScheduler đã khởi động: Email (15p), Watch Folder (5p), AI Refresh (02:00), Weekly Report (CN 20:00).")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
