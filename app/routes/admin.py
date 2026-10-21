from functools import wraps

import click
from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.forms import UserForm
from app.models import User


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped_view(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped_view


@admin_bp.route("/users/new", methods=["GET", "POST"])
@admin_required
def create_user():
    form = UserForm()
    if form.validate_on_submit():
        member_id = form.member_id.data.strip()
        email = form.email.data.strip().lower()
        existing_user = db.session.scalar(
            db.select(User).where(
                or_(User.member_id == member_id, User.email == email)
            )
        )
        if existing_user:
            flash("That member ID or email is already in use.", "error")
        else:
            user = User(
                member_id=member_id,
                firstname=form.firstname.data.strip(),
                lastname=form.lastname.data.strip(),
                email=email,
                password_hash=generate_password_hash(form.password.data),
            is_admin=form.is_admin.data,
            )
            db.session.add(user)
            db.session.commit()
            flash("Account created.", "success")
            return redirect(url_for("main.index"))

    return render_template("admin/create_user.html", form=form)


@click.command("create-admin")
def create_admin_command():
    """Create an administrator from the command line for initial setup."""
    from flask import current_app

    with current_app.app_context():
        member_id = click.prompt("Member ID").strip()
        firstname = click.prompt("First name").strip()
        lastname = click.prompt("Last name").strip()
        email = click.prompt("Email").strip().lower()
        password = click.prompt(
            "Password (at least 8 characters)", hide_input=True, confirmation_prompt=True
        )

        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")

        existing_user = db.session.scalar(
            db.select(User).where(
                or_(User.member_id == member_id, User.email == email)
            )
        )
        if existing_user:
            raise click.ClickException("That member ID or email is already in use.")

        user = User(
            member_id=member_id,
            firstname=firstname,
            lastname=lastname,
            email=email,
            password_hash=generate_password_hash(password),
            is_admin=True,
        )
        db.session.add(user)
        db.session.commit()
        click.echo(f"Administrator account {member_id} created.")
