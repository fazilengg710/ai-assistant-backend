"""
Subscriptions, Payments (Stripe), and Integrations endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from app.db.database import get_db
from app.models.models import User, Subscription, Payment, Integration, AuditLog
from app.schemas.schemas import (
    SubscriptionCreateRequest, SubscriptionResponse, CheckoutSessionResponse,
    PaymentResponse, IntegrationCreateRequest, IntegrationResponse,
    MessageResponse,
)
from app.core.dependencies import get_current_user
from app.core.config import settings

subscriptions_router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])
payments_router = APIRouter(prefix="/payments", tags=["Payments"])
integrations_router = APIRouter(prefix="/integrations", tags=["Integrations"])


# ─── Subscriptions ────────────────────────────────────────────────────────────

@subscriptions_router.post("/checkout", response_model=CheckoutSessionResponse)
async def create_checkout_session(
    payload: SubscriptionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a Stripe checkout session for subscription purchase."""
    try:
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY

        price_id = (
            settings.STRIPE_MONTHLY_PRICE_ID
            if payload.plan_type == "monthly"
            else settings.STRIPE_ANNUAL_PRICE_ID
        )

        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            mode="subscription",
            line_items=[{"price": price_id, "quantity": 1}],
            customer_email=current_user.email,
            metadata={"user_id": str(current_user.user_id), "plan_type": payload.plan_type},
            success_url="https://yourdomain.com/subscription/success?session_id={CHECKOUT_SESSION_ID}",
            cancel_url="https://yourdomain.com/subscription/cancel",
        )
        return CheckoutSessionResponse(checkout_url=session.url, session_id=session.id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Payment gateway error: {str(e)}")


@subscriptions_router.get("/me", response_model=Optional[SubscriptionResponse])
async def get_my_subscription(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Subscription)
        .where(Subscription.user_id == current_user.user_id, Subscription.status == "active")
        .order_by(Subscription.start_date.desc())
    )
    return result.scalar_one_or_none()


@subscriptions_router.post("/cancel", response_model=MessageResponse)
async def cancel_subscription(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Subscription).where(Subscription.user_id == current_user.user_id, Subscription.status == "active")
    )
    sub = result.scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=404, detail="No active subscription found")

    try:
        import stripe
        stripe.api_key = settings.STRIPE_SECRET_KEY
        if sub.stripe_subscription_id:
            stripe.Subscription.modify(sub.stripe_subscription_id, cancel_at_period_end=True)
    except Exception:
        pass

    sub.auto_renew = False
    db.add(AuditLog(user_id=current_user.user_id, action_type="SUBSCRIPTION_CANCEL", entity_type="SUBSCRIPTION", entity_id=str(sub.subscription_id)))
    return MessageResponse(message="Subscription will cancel at period end")


# ─── Stripe Webhook ───────────────────────────────────────────────────────────

@subscriptions_router.post("/webhook/stripe")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Handle Stripe webhook events for subscription lifecycle management."""
    import stripe
    stripe.api_key = settings.STRIPE_SECRET_KEY
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    try:
        event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        user_id = int(session["metadata"]["user_id"])
        plan_type = session["metadata"]["plan_type"]
        stripe_sub_id = session.get("subscription")

        days = 30 if plan_type == "monthly" else 365
        sub = Subscription(
            user_id=user_id,
            plan_type=plan_type,
            status="active",
            start_date=datetime.now(timezone.utc),
            end_date=datetime.now(timezone.utc) + timedelta(days=days),
            stripe_subscription_id=stripe_sub_id,
        )
        db.add(sub)
        await db.flush()

        # Update user subscription_type
        user_result = await db.execute(select(User).where(User.user_id == user_id))
        user = user_result.scalar_one_or_none()
        if user:
            user.subscription_type = plan_type
            db.add(user)

        payment = Payment(
            user_id=user_id,
            amount=session.get("amount_total", 0) / 100,
            payment_status="completed",
            payment_method="card",
            transaction_id=session.get("payment_intent"),
            subscription_id=sub.subscription_id,
        )
        db.add(payment)

    elif event["type"] == "customer.subscription.deleted":
        stripe_sub_id = event["data"]["object"]["id"]
        result = await db.execute(select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id))
        sub = result.scalar_one_or_none()
        if sub:
            sub.status = "cancelled"
            user_result = await db.execute(select(User).where(User.user_id == sub.user_id))
            user = user_result.scalar_one_or_none()
            if user:
                user.subscription_type = None

    elif event["type"] == "invoice.payment_failed":
        # Notify user of failed payment
        pass

    return {"status": "ok"}


# ─── Payments ─────────────────────────────────────────────────────────────────

@payments_router.get("/", response_model=List[PaymentResponse])
async def list_payments(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Payment).where(Payment.user_id == current_user.user_id).order_by(Payment.created_at.desc())
    )
    return result.scalars().all()


@payments_router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(payment_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Payment).where(Payment.payment_id == payment_id, Payment.user_id == current_user.user_id))
    payment = result.scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return payment


# ─── Integrations ─────────────────────────────────────────────────────────────

@integrations_router.post("/", response_model=IntegrationResponse, status_code=201)
async def connect_integration(
    payload: IntegrationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Check if already connected
    result = await db.execute(
        select(Integration).where(Integration.user_id == current_user.user_id, Integration.app_name == payload.app_name)
    )
    existing = result.scalar_one_or_none()
    if existing:
        # Update tokens
        existing.access_token = payload.access_token
        existing.refresh_token = payload.refresh_token
        existing.token_expires_at = payload.token_expires_at
        existing.status = "active"
        db.add(existing)
        return existing

    integration = Integration(user_id=current_user.user_id, **payload.model_dump())
    db.add(integration)
    await db.flush()
    db.add(AuditLog(user_id=current_user.user_id, action_type="INTEGRATION_CONNECTED", entity_type="INTEGRATION", entity_id=payload.app_name))
    return integration


@integrations_router.get("/", response_model=List[IntegrationResponse])
async def list_integrations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Integration).where(Integration.user_id == current_user.user_id))
    return result.scalars().all()


@integrations_router.delete("/{integration_id}", response_model=MessageResponse)
async def disconnect_integration(
    integration_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Integration).where(Integration.integration_id == integration_id, Integration.user_id == current_user.user_id)
    )
    integration = result.scalar_one_or_none()
    if not integration:
        raise HTTPException(status_code=404, detail="Integration not found")
    integration.status = "inactive"
    db.add(integration)
    return MessageResponse(message=f"{integration.app_name} disconnected")
