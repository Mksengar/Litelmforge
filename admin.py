from flask import Blueprint, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from models import User, Driver, Ride, Subscription, Rating, db
from utils.helpers import success_response, error_response
from datetime import datetime, date
from sqlalchemy import func

admin_bp = Blueprint("admin", __name__)


def require_admin():
    identity = get_jwt_identity()
    return identity.startswith("admin:")


# ─── Dashboard Statistics ─────────────────────────────────────────────────────
@admin_bp.route("/dashboard", methods=["GET"])
@jwt_required()
def dashboard():
    if not require_admin():
        return error_response("Admin access required", 403)

    today          = date.today()
    total_users    = User.query.count()
    total_drivers  = Driver.query.count()
    approved_drivers = Driver.query.filter_by(is_approved=True).count()
    pending_drivers  = Driver.query.filter_by(is_approved=False).count()
    total_rides    = Ride.query.count()
    completed_rides= Ride.query.filter_by(status="completed").count()
    active_subs    = Subscription.query.filter(
        Subscription.status    == "active",
        Subscription.start_date <= today,
        Subscription.end_date   >= today,
    ).count()
    subscription_revenue = db.session.query(func.sum(Subscription.amount_paid))\
                             .filter_by(status="active").scalar() or 0

    return success_response({
        "total_users":           total_users,
        "total_drivers":         total_drivers,
        "approved_drivers":      approved_drivers,
        "pending_drivers":       pending_drivers,
        "total_rides":           total_rides,
        "completed_rides":       completed_rides,
        "active_subscriptions":  active_subs,
        "subscription_revenue":  round(float(subscription_revenue), 2),
    })


# ─── Manage Users ─────────────────────────────────────────────────────────────
@admin_bp.route("/users", methods=["GET"])
@jwt_required()
def list_users():
    if not require_admin():
        return error_response("Admin access required", 403)
    page     = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    search   = request.args.get("search", "")

    query = User.query
    if search:
        query = query.filter(
            User.name.ilike(f"%{search}%") | User.email.ilike(f"%{search}%") | User.phone.ilike(f"%{search}%")
        )
    users = query.order_by(User.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return success_response({
        "users":        [u.to_dict() for u in users.items],
        "total":        users.total,
        "pages":        users.pages,
        "current_page": users.page,
    })


@admin_bp.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@jwt_required()
def toggle_user_status(user_id):
    if not require_admin():
        return error_response("Admin access required", 403)
    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    status = "activated" if user.is_active else "deactivated"
    return success_response(user.to_dict(), f"User {status}")


# ─── Manage Drivers ───────────────────────────────────────────────────────────
@admin_bp.route("/drivers", methods=["GET"])
@jwt_required()
def list_drivers():
    if not require_admin():
        return error_response("Admin access required", 403)
    page        = request.args.get("page", 1, type=int)
    per_page    = request.args.get("per_page", 20, type=int)
    approved    = request.args.get("approved")  # "true" | "false" | None
    search      = request.args.get("search", "")

    query = Driver.query
    if approved is not None:
        query = query.filter_by(is_approved=(approved.lower() == "true"))
    if search:
        query = query.filter(
            Driver.name.ilike(f"%{search}%") | Driver.email.ilike(f"%{search}%") | Driver.vehicle_number.ilike(f"%{search}%")
        )
    drivers = query.order_by(Driver.created_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return success_response({
        "drivers":      [d.to_dict() for d in drivers.items],
        "total":        drivers.total,
        "pages":        drivers.pages,
        "current_page": drivers.page,
    })


@admin_bp.route("/drivers/<int:driver_id>/approve", methods=["POST"])
@jwt_required()
def approve_driver(driver_id):
    if not require_admin():
        return error_response("Admin access required", 403)
    driver = Driver.query.get_or_404(driver_id)
    driver.is_approved = True
    db.session.commit()
    return success_response(driver.to_dict(), "Driver approved")


@admin_bp.route("/drivers/<int:driver_id>/toggle-status", methods=["POST"])
@jwt_required()
def toggle_driver_status(driver_id):
    if not require_admin():
        return error_response("Admin access required", 403)
    driver = Driver.query.get_or_404(driver_id)
    driver.is_active = not driver.is_active
    if not driver.is_active:
        driver.is_available = False
    db.session.commit()
    status = "activated" if driver.is_active else "deactivated"
    return success_response(driver.to_dict(), f"Driver {status}")


# ─── Manage Rides ─────────────────────────────────────────────────────────────
@admin_bp.route("/rides", methods=["GET"])
@jwt_required()
def list_rides():
    if not require_admin():
        return error_response("Admin access required", 403)
    page     = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    status   = request.args.get("status")

    query = Ride.query
    if status:
        query = query.filter_by(status=status)
    rides = query.order_by(Ride.requested_at.desc()).paginate(page=page, per_page=per_page, error_out=False)
    return success_response({
        "rides":        [r.to_dict() for r in rides.items],
        "total":        rides.total,
        "pages":        rides.pages,
        "current_page": rides.page,
    })


# ─── Manage Subscriptions ─────────────────────────────────────────────────────
@admin_bp.route("/subscriptions", methods=["GET"])
@jwt_required()
def list_subscriptions():
    if not require_admin():
        return error_response("Admin access required", 403)
    page     = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 20, type=int)
    subs     = Subscription.query.order_by(Subscription.created_at.desc())\
                                 .paginate(page=page, per_page=per_page, error_out=False)
    return success_response({
        "subscriptions": [s.to_dict() for s in subs.items],
        "total":         subs.total,
        "pages":         subs.pages,
        "current_page":  subs.page,
    })


# ─── Reports ──────────────────────────────────────────────────────────────────
@admin_bp.route("/reports/daily", methods=["GET"])
@jwt_required()
def daily_report():
    if not require_admin():
        return error_response("Admin access required", 403)
    report_date = request.args.get("date", date.today().isoformat())
    try:
        target = datetime.strptime(report_date, "%Y-%m-%d").date()
    except ValueError:
        return error_response("Invalid date format. Use YYYY-MM-DD")

    rides = Ride.query.filter(
        func.date(Ride.requested_at) == target
    ).all()
    completed = [r for r in rides if r.status == "completed"]
    revenue   = sum(r.final_fare or 0 for r in completed)

    new_subs = Subscription.query.filter(
        func.date(Subscription.created_at) == target
    ).all()
    sub_revenue = sum(s.amount_paid for s in new_subs)

    return success_response({
        "date":               report_date,
        "total_rides":        len(rides),
        "completed_rides":    len(completed),
        "ride_revenue":       round(revenue, 2),
        "new_subscriptions":  len(new_subs),
        "subscription_revenue": round(sub_revenue, 2),
        "new_users":          User.query.filter(func.date(User.created_at) == target).count(),
        "new_drivers":        Driver.query.filter(func.date(Driver.created_at) == target).count(),
    })
