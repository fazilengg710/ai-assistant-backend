"""
Email service using SMTP/AWS SES.
"""
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.core.config import settings
import structlog

logger = structlog.get_logger()


async def send_email(to_email: str, subject: str, html_body: str):
    """Send email via SMTP."""
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.EMAIL_FROM
        msg["To"] = to_email
        msg.attach(MIMEText(html_body, "html"))

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            server.starttls()
            server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.sendmail(settings.EMAIL_FROM, to_email, msg.as_string())
        logger.info("email_sent", to=to_email, subject=subject)
    except Exception as e:
        logger.error("email_failed", to=to_email, error=str(e))


async def send_verification_email(email: str, name: str, otp: str):
    html = f"""
    <html><body>
    <h2>Welcome to AI Personal Assistant, {name}!</h2>
    <p>Your verification code is:</p>
    <h1 style="color:#4F46E5;letter-spacing:8px">{otp}</h1>
    <p>This code expires in {settings.OTP_EXPIRE_MINUTES} minutes.</p>
    </body></html>
    """
    await send_email(email, "Verify your AI Assistant account", html)


async def send_password_reset_email(email: str, name: str, otp: str):
    html = f"""
    <html><body>
    <h2>Password Reset Request</h2>
    <p>Hi {name}, your password reset OTP is:</p>
    <h1 style="color:#DC2626;letter-spacing:8px">{otp}</h1>
    <p>This code expires in {settings.OTP_EXPIRE_MINUTES} minutes. If you didn't request this, ignore this email.</p>
    </body></html>
    """
    await send_email(email, "AI Assistant - Password Reset OTP", html)


async def send_subscription_confirmation(email: str, name: str, plan: str):
    html = f"""
    <html><body>
    <h2>Subscription Activated!</h2>
    <p>Hi {name}, your <strong>{plan}</strong> subscription is now active.</p>
    <p>Enjoy all premium AI features!</p>
    </body></html>
    """
    await send_email(email, "AI Assistant - Subscription Confirmed", html)
