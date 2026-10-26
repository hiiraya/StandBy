from datetime import date

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import (
    BooleanField,
    DateField,
    EmailField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
)
from wtforms.validators import DataRequired, Email, Length

# Shared by dashboard form controls; styled through .wtfinput in palette.css
INPUT_CLASS = "wtfinput"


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


# Locations where a checklist can be submitted. Kept here so the form and the
# model agree on the same set of values.
LOCATIONS = ("COG Dasma-Main", "COG Silang")


class ChecklistForm(FlaskForm):
    """Photo submission for one service checklist."""

    operator = StringField(
        "Operator",
        validators=[DataRequired(), Length(max=100)],
        render_kw={"class": INPUT_CLASS, "placeholder": "Operator name"},
    )
    service_date = DateField(
        "Date",
        validators=[DataRequired()],
        default=date.today,
        render_kw={"class": INPUT_CLASS},
    )
    venue = SelectField(
        "Location",
        choices=[(location, location) for location in LOCATIONS],
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    photo = FileField(
        "Checklist photo (PNG or JPG)",
        validators=[
            FileRequired("Attach the checklist photo."),
            FileAllowed(["png", "jpg", "jpeg"], "PNG and JPG images only."),
        ],
        render_kw={"class": INPUT_CLASS, "accept": "image/png,image/jpeg"},
    )
    submit = SubmitField("Submit checklist")
