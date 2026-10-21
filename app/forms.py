from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField, BooleanField
from wtforms.validators import DataRequired


class LoginForm(FlaskForm):
    member_id = StringField(
        validators=[DataRequired()],
        render_kw={"placeholder": "Member ID"},
    )

    password = PasswordField(
        validators=[DataRequired()],
        render_kw={"placeholder": "Password"},
    )

    submit = SubmitField("Login")
