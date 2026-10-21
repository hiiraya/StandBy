from flask import Blueprint, flash, redirect, render_template, url_for
from flask_login import login_user, logout_user
from werkzeug.security import check_password_hash

from app.extensions import db
from app.forms import LoginForm
from app.models import User

login_bp = Blueprint("login", __name__)

@login_bp.route('/login', methods=['GET', 'POST'])
def index():
    form = LoginForm()
    if form.validate_on_submit():
        user = db.session.scalar(
            db.select(User).where(User.member_id == form.member_id.data.strip())
        )
        if user is None or not check_password_hash(user.password_hash, form.password.data):
            flash("The member ID or password is incorrect.", "error")
        else:
            login_user(user)
            return redirect(url_for("main.index"))

    return render_template('login.html', form=form)


@login_bp.route('/logout', methods=['POST'])
def logout():
    logout_user()
    return redirect(url_for("login.index"))
