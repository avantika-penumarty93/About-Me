"""
Sends inquiry emails to camps via Gmail SMTP.
Requires EMAIL_SENDER + EMAIL_PASSWORD (Gmail App Password) in .env
"""

import smtplib
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import config
from scraper import Camp


def _build_email(camp: Camp) -> tuple[str, str]:
    if camp.unanswered_questions:
        lines = [q.strip() for q in camp.unanswered_questions.split("\n") if q.strip()]
        questions_block = "\n".join(f"  • {q}" for q in lines)
    else:
        questions_block = "  • Could you share details about available amenities, pricing, and any work/contribution requirements?"
    subject = config.EMAIL_SUBJECT_TEMPLATE.format(camp_name=camp.name)
    body = config.EMAIL_BODY_TEMPLATE.format(camp_name=camp.name, questions=questions_block)
    return subject, body


def send_emails(camps: list[Camp], dry_run: bool = True) -> list[dict]:
    log: list[dict] = []
    candidates = [c for c in camps if c.contact_email and (c.unanswered_questions or c.amenity_score < 6)]
    if not candidates:
        print("[emailer] No camps need emails.")
        return log
    print(f"\n[emailer] {'DRY RUN – ' if dry_run else ''}Preparing {len(candidates)} emails ...")
    smtp = None
    if not dry_run:
        if not config.EMAIL_SENDER or not config.EMAIL_PASSWORD:
            print("[emailer] ERROR: EMAIL_SENDER / EMAIL_PASSWORD not set in .env")
            return log
        smtp = smtplib.SMTP(config.EMAIL_SMTP_HOST, config.EMAIL_SMTP_PORT)
        smtp.ehlo(); smtp.starttls(); smtp.login(config.EMAIL_SENDER, config.EMAIL_PASSWORD)
    for camp in candidates:
        subject, body = _build_email(camp)
        if dry_run:
            print(f"\nTO: {camp.contact_email}\nSUBJECT: {subject}\n{body}")
            status = "dry-run"
        else:
            try:
                msg = MIMEMultipart("alternative")
                msg["Subject"] = subject; msg["From"] = config.EMAIL_SENDER; msg["To"] = camp.contact_email
                msg.attach(MIMEText(body, "plain"))
                smtp.sendmail(config.EMAIL_SENDER, camp.contact_email, msg.as_string())
                status = "sent"
                print(f"  ✓ Sent → {camp.contact_email} ({camp.name})")
                time.sleep(2)
            except Exception as e:
                status = f"error: {e}"
                print(f"  ✗ Failed → {camp.contact_email} ({camp.name}): {e}")
        log.append({"camp_name": camp.name, "email": camp.contact_email, "subject": subject, "status": status, "questions": camp.unanswered_questions})
    if smtp:
        smtp.quit()
    return log
