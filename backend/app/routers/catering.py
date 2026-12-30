import secrets
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import ensure_branch_access, require_roles
from app.models import (
    AuditLog,
    Branch,
    CateringInvoice,
    CateringInvoiceStatus,
    User,
    UserRole,
)
from app.schemas.catering import (
    CateringInvoiceCreate,
    CateringInvoiceOut,
    CateringPaymentRecordRequest,
)
from app.services.pdf_invoice import (
    generate_catering_invoice_pdf,
    render_catering_invoice_pdf_bytes,
)
from app.utils.storage import read_storage_bytes, resolve_storage_url, save_invoice_pdf_bytes

router = APIRouter(tags=["catering"])


def _generate_invoice_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    for _ in range(10):
        digits = f"{secrets.randbelow(9000) + 1000}"
        candidate = f"INV-MS-{year}-{digits}"
        if db.scalar(select(CateringInvoice.id).where(CateringInvoice.invoice_number == candidate)) is None:
            return candidate
    raise RuntimeError("Could not generate a unique catering invoice number.")


def _derive_invoice_status(
    *,
    total_amount: Decimal,
    deposit_required: Decimal,
    amount_paid: Decimal,
    mark_as_sent: bool = False,
) -> CateringInvoiceStatus:
    if amount_paid >= total_amount and total_amount > Decimal("0"):
        return CateringInvoiceStatus.FULLY_PAID
    if amount_paid > Decimal("0") and amount_paid >= deposit_required:
        return CateringInvoiceStatus.DEPOSIT_PAID
    if amount_paid > Decimal("0"):
        return CateringInvoiceStatus.DEPOSIT_PAID
    return CateringInvoiceStatus.SENT if mark_as_sent else CateringInvoiceStatus.DRAFT


def _serialize_invoice(invoice: CateringInvoice) -> CateringInvoiceOut:
    branch = invoice.branch
    balance_due = max(Decimal("0.00"), Decimal(invoice.total_amount) - Decimal(invoice.amount_paid))
    return CateringInvoiceOut(
        id=invoice.id,
        invoice_number=invoice.invoice_number,
        branch_id=invoice.branch_id,
        branch_name=branch.name,
        branch_state=branch.state,
        branch_address=branch.address,
        branch_phone=branch.phone,
        bank_name=branch.bank_name,
        account_number=branch.account_number,
        account_name=branch.account_name,
        client_name=invoice.client_name,
        client_phone=invoice.client_phone,
        event_date=invoice.event_date,
        event_location=invoice.event_location,
        line_items_json=invoice.line_items_json,
        subtotal=invoice.subtotal,
        discount=invoice.discount,
        total_amount=invoice.total_amount,
        deposit_required=invoice.deposit_required,
        amount_paid=invoice.amount_paid,
        balance_due=balance_due,
        status=invoice.status,
        receipt_url=resolve_storage_url(invoice.receipt_url),
        pdf_url=resolve_storage_url(invoice.pdf_url),
        created_at=invoice.created_at,
    )


@router.post(
    "/api/v1/admin/catering/invoices",
    response_model=CateringInvoiceOut,
    status_code=status.HTTP_201_CREATED,
)
def create_catering_invoice(
    payload: CateringInvoiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> CateringInvoiceOut:
    target_branch_id = payload.branch_id or current_user.branch_id
    if target_branch_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="branch_id is required when creating an invoice as super_admin.",
        )
    ensure_branch_access(current_user, target_branch_id)

    branch = db.scalar(select(Branch).where(Branch.id == target_branch_id, Branch.is_active.is_(True)))
    if branch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found.")

    subtotal = Decimal("0.00")
    line_items_snapshot = []
    for item in payload.line_items:
        unit_price = Decimal(item.unit_price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        line_total = (unit_price * item.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        subtotal += line_total
        line_items_snapshot.append(
            {
                "description": item.description.strip(),
                "quantity": item.quantity,
                "unit_price": str(unit_price),
                "line_total": str(line_total),
            }
        )

    discount = Decimal(payload.discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if discount > subtotal:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Discount cannot exceed invoice subtotal.",
        )

    total_amount = (subtotal - discount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    deposit_required = (
        total_amount * Decimal(payload.deposit_percent) / Decimal("100")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    amount_paid = min(
        total_amount,
        Decimal(payload.amount_paid).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
    )

    inv_status = _derive_invoice_status(
        total_amount=total_amount,
        deposit_required=deposit_required,
        amount_paid=amount_paid,
        mark_as_sent=payload.mark_as_sent,
    )

    invoice = CateringInvoice(
        invoice_number=_generate_invoice_number(db),
        branch_id=branch.id,
        client_name=payload.client_name.strip(),
        client_phone=payload.client_phone.strip(),
        event_date=payload.event_date,
        event_location=payload.event_location.strip(),
        line_items_json=line_items_snapshot,
        subtotal=subtotal,
        discount=discount,
        total_amount=total_amount,
        deposit_required=deposit_required,
        amount_paid=amount_paid,
        status=inv_status,
        created_by=current_user.id,
    )
    db.add(invoice)
    db.flush()

    invoice.pdf_url = generate_catering_invoice_pdf(invoice, branch)

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=branch.id,
            action="catering_invoice_created",
            entity_type="catering_invoice",
            entity_id=str(invoice.id),
            metadata_json={
                "invoice_number": invoice.invoice_number,
                "total_amount": str(total_amount),
                "deposit_required": str(deposit_required),
            },
        )
    )
    db.commit()

    loaded = db.scalar(
        select(CateringInvoice)
        .options(selectinload(CateringInvoice.branch))
        .where(CateringInvoice.id == invoice.id)
    )
    return _serialize_invoice(loaded)


@router.get("/api/v1/admin/catering/invoices", response_model=list[CateringInvoiceOut])
def list_catering_invoices(
    branch_id: UUID | None = Query(default=None),
    invoice_status: CateringInvoiceStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER, UserRole.CASHIER)
    ),
) -> list[CateringInvoiceOut]:
    query = (
        select(CateringInvoice)
        .options(selectinload(CateringInvoice.branch))
        .order_by(CateringInvoice.created_at.desc())
    )

    if current_user.role == UserRole.SUPER_ADMIN:
        if branch_id is not None:
            query = query.where(CateringInvoice.branch_id == branch_id)
    else:
        if branch_id is not None:
            ensure_branch_access(current_user, branch_id)
        query = query.where(CateringInvoice.branch_id == current_user.branch_id)

    if invoice_status is not None:
        query = query.where(CateringInvoice.status == invoice_status)

    invoices = db.scalars(query).all()
    return [_serialize_invoice(inv) for inv in invoices]


@router.patch(
    "/api/v1/admin/catering/invoices/{invoice_id}/payment",
    response_model=CateringInvoiceOut,
)
def record_catering_payment(
    invoice_id: UUID,
    payload: CateringPaymentRecordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER, UserRole.CASHIER)
    ),
) -> CateringInvoiceOut:
    invoice = db.scalar(
        select(CateringInvoice)
        .options(selectinload(CateringInvoice.branch))
        .where(CateringInvoice.id == invoice_id)
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

    ensure_branch_access(current_user, invoice.branch_id)

    if invoice.status == CateringInvoiceStatus.CANCELLED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot record payment on a cancelled invoice.",
        )

    added = Decimal(payload.payment_amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    new_paid = min(Decimal(invoice.total_amount), Decimal(invoice.amount_paid) + added)
    invoice.amount_paid = new_paid
    if payload.receipt_url:
        invoice.receipt_url = payload.receipt_url.strip()

    invoice.status = _derive_invoice_status(
        total_amount=Decimal(invoice.total_amount),
        deposit_required=Decimal(invoice.deposit_required),
        amount_paid=new_paid,
    )
    invoice.pdf_url = generate_catering_invoice_pdf(invoice, invoice.branch)

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=invoice.branch_id,
            action="catering_invoice_payment_recorded",
            entity_type="catering_invoice",
            entity_id=str(invoice.id),
            metadata_json={
                "invoice_number": invoice.invoice_number,
                "payment_added": str(added),
                "amount_paid": str(new_paid),
                "status": invoice.status.value,
            },
        )
    )
    db.commit()
    db.refresh(invoice)
    return _serialize_invoice(invoice)


@router.get("/api/v1/catering/invoices/{invoice_number}", response_model=CateringInvoiceOut)
def get_public_catering_invoice(
    invoice_number: str, db: Session = Depends(get_db)
) -> CateringInvoiceOut:
    invoice = db.scalar(
        select(CateringInvoice)
        .options(selectinload(CateringInvoice.branch))
        .where(CateringInvoice.invoice_number == invoice_number.upper())
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")
    return _serialize_invoice(invoice)


@router.get("/api/v1/catering/invoices/{invoice_number}/pdf")
def download_catering_invoice_pdf(
    invoice_number: str, db: Session = Depends(get_db)
) -> Response:
    invoice = db.scalar(
        select(CateringInvoice)
        .options(selectinload(CateringInvoice.branch))
        .where(CateringInvoice.invoice_number == invoice_number.upper())
    )
    if invoice is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invoice not found.")

    object_key = f"invoices/{invoice.invoice_number}.pdf"
    pdf_bytes = read_storage_bytes(object_key)
    if pdf_bytes is None:
        pdf_bytes = render_catering_invoice_pdf_bytes(invoice, invoice.branch)
        save_invoice_pdf_bytes(invoice.invoice_number, pdf_bytes)

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{invoice.invoice_number}.pdf"'},
    )
