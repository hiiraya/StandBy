from flask_wtf import FlaskForm
from wtforms import BooleanField, EmailField, PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length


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


class UserForm(FlaskForm):
    member_id = StringField(
        "Member ID",
        validators=[DataRequired(), Length(max=20)],
        render_kw={"placeholder": "Member ID"},
    )
    firstname = StringField(
        "First name",
        validators=[DataRequired(), Length(max=50)],
        render_kw={"placeholder": "First name"},
    )
    lastname = StringField(
        "Last name",
        validators=[DataRequired(), Length(max=50)],
        render_kw={"placeholder": "Last name"},
    )
    email = EmailField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=120)],
        render_kw={"placeholder": "Email"},
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8, max=128)],
        render_kw={"placeholder": "Temporary password"},
    )
    is_admin = BooleanField("Administrator account")
    submit = SubmitField("Create account")
