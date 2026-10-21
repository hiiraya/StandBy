from flask import Blueprint, render_template
from app.forms import LoginForm

login_bp = Blueprint("login", __name__)

@login_bp.route('/login')
def index():
    form = LoginForm()
    return render_template('login.html', form=form)
