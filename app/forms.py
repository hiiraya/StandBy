
from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import (
    BooleanField,
    DateField,
    DateTimeLocalField,
    HiddenField,
    IntegerField,
    EmailField,
    PasswordField,
    RadioField,
    SelectField,
    SelectMultipleField,
    StringField,
    TimeField,
    SubmitField,
    TextAreaField,
    widgets,
)
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)

from app.constants import (
    LOCATIONS,
    MAX_GRADUATION_YEAR,
    MIN_GRADUATION_YEAR,
)
from app.models.incident import PRIORITIES, PRIORITY_MEDIUM
from app.models.schedule import ROLES
from app.utils import today_pht

# Shared by dashboard form controls; styled through .wtfinput in palette.css
INPUT_CLASS = "wtfinput"


class LoginForm(FlaskForm):
    # Kept as ``member_id`` for the existing login post contract, but the
    # value can be either the permanent ID or the email on the member profile.
    member_id = StringField(
        "Member ID or email",
        validators=[DataRequired(), Length(max=120)],
        render_kw={
            "placeholder": "2025-1-00001 or name@example.com",
            "autocomplete": "username",
            "autocapitalize": "none",
            "spellcheck": "false",
        },
    )

    password = PasswordField(
        validators=[DataRequired()],
        render_kw={"placeholder": "Password"},
    )

    submit = SubmitField("Login")


class UserForm(FlaskForm):
    graduation_year = IntegerField(
        "Graduation year",
        validators=[
            DataRequired(),
            NumberRange(
                min=MIN_GRADUATION_YEAR,
                max=MAX_GRADUATION_YEAR,
                message="Enter a graduation year from 2000 to 2099.",
            ),
        ],
        render_kw={
            "placeholder": "2025",
            "min": MIN_GRADUATION_YEAR,
            "max": MAX_GRADUATION_YEAR,
            "step": 1,
            "inputmode": "numeric",
            "autocomplete": "off",
        },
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
    birthday = DateField(
        "Birthday",
        validators=[Optional()],
        render_kw={"class": INPUT_CLASS},
    )
    phone_number = StringField(
        "Contact number",
        validators=[Optional(), Length(max=30)],
        render_kw={"placeholder": "+63 9XX XXX XXXX"},
    )
    location = SelectField(
        "Satellite",
        choices=[(location, location) for location in LOCATIONS],
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    is_admin = BooleanField("Administrator account")
    submit = SubmitField("Add member")


class ChecklistForm(FlaskForm):
    """Service-window and photo submission for one service checklist."""

    operator = StringField(
        "Operator",
        validators=[DataRequired(), Length(max=100)],
        render_kw={"class": INPUT_CLASS, "placeholder": "Operator name"},
    )
    service_date = DateField(
        "Date",
        validators=[DataRequired()],
        default=today_pht,
        render_kw={"class": INPUT_CLASS},
    )
    venue = SelectField(
        "Location",
        choices=[(location, location) for location in LOCATIONS],
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    system_open_time = TimeField(
        "System Open",
        validators=[Optional()],
        render_kw={"class": INPUT_CLASS},
    )
    system_off_time = TimeField(
        "System Off",
        validators=[Optional()],
        render_kw={"class": INPUT_CLASS},
    )
    photo = FileField(
        "Checklist photo (PNG or JPG)",
        validators=[
            FileRequired("Attach the checklist photo."),
            FileAllowed(["png", "jpg", "jpeg"], "PNG and JPG images only."),
        ],
        render_kw={
            "class": INPUT_CLASS,
            "accept": "image/png,image/jpeg",
            "capture": "environment",
        },
    )
    submit = SubmitField("Submit checklist")

    def validate_system_off_time(self, field):
        """Keep a recorded service window in chronological local (PHT) order."""
        if (
            self.system_open_time.data
            and field.data
            and field.data <= self.system_open_time.data
        ):
            raise ValidationError("System Off must be later than System Open.")


class MultiCheckboxField(SelectMultipleField):
    """Select field rendered as a list of checkboxes instead of a listbox."""

    widget = widgets.ListWidget(prefix_label=False)
    option_widget = widgets.CheckboxInput()


class ScheduleEventForm(FlaskForm):
    """Admin: configure one service slot and its three lighting roles."""

    # ``event_id`` is blank for a new service run and lets the same editor save
    # several Main/Mid/etc. slots on a single date without overwriting them.
    event_id = HiddenField("Event ID")
    day = HiddenField("Day")
    title = StringField(
        "Service",
        validators=[DataRequired(), Length(max=150)],
        render_kw={"class": INPUT_CLASS, "placeholder": "e.g. Sunday Service"},
    )
    slot_name = StringField(
        "Service slot",
        validators=[DataRequired(), Length(max=80)],
        render_kw={"class": INPUT_CLASS, "placeholder": "e.g. Main slot or Mid slot"},
    )
    starts_at = DateTimeLocalField(
        "Starts",
        format="%Y-%m-%dT%H:%M",
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    venue = SelectField(
        "Location",
        choices=[(location, location) for location in LOCATIONS],
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    notes = StringField(
        "Notes",
        validators=[Optional(), Length(max=255)],
        render_kw={"class": INPUT_CLASS, "placeholder": "Optional"},
    )
    light_director_id = SelectField(
        "Light Director",
        coerce=int,
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    light_assist_id = SelectField(
        "Light Assist",
        coerce=int,
        validators=[Optional()],
        render_kw={"class": INPUT_CLASS},
    )
    observer_id = SelectField(
        "Observer",
        coerce=int,
        validators=[Optional()],
        render_kw={"class": INPUT_CLASS},
    )
    submit = SubmitField("Save day")

    def set_crew_choices(self, users):
        choices = [(user.id, f"{user.firstname} {user.lastname} ({user.member_id})")
                   for user in users]
        director_choices = [(0, "— pick a light director —")] + choices
        optional_choices = [(0, "— none —")] + choices
        self.light_director_id.choices = director_choices
        self.light_assist_id.choices = optional_choices
        self.observer_id.choices = optional_choices


class ScheduleResponseForm(FlaskForm):
    """Member: confirm or decline a slot, with a reason when declining."""

    action = SelectField(
        "Response",
        choices=[("confirm", "I can make it"), ("decline", "I can't make it")],
        validators=[DataRequired()],
    )
    reason = TextAreaField(
        "Reason",
        validators=[Optional(), Length(max=500)],
        render_kw={
            "class": INPUT_CLASS,
            "rows": 3,
            "placeholder": "Why can't you make it? The admin will arrange a swap.",
        },
    )
    submit = SubmitField("Send response")


class IncidentForm(FlaskForm):
    """Member: log a problem for the admins to triage."""

    title = StringField(
        "What happened",
        validators=[DataRequired(), Length(max=150)],
        render_kw={"class": INPUT_CLASS, "placeholder": "Short summary"},
    )
    priority = RadioField(
        "Priority",
        choices=[(value, value) for value in PRIORITIES],
        validators=[DataRequired()],
        default=PRIORITY_MEDIUM,
    )
    location = RadioField(
        "Location",
        choices=[(location, location) for location in LOCATIONS],
        validators=[DataRequired()],
    )
    description = TextAreaField(
        "Details",
        validators=[DataRequired(), Length(max=2000)],
        render_kw={
            "class": INPUT_CLASS,
            "rows": 4,
            "placeholder": "What happened, what you tried, and what is needed",
        },
    )
    photo = FileField(
        "Photo (optional, PNG or JPG)",
        validators=[FileAllowed(["png", "jpg", "jpeg"], "PNG and JPG images only.")],
        render_kw={
            "class": INPUT_CLASS,
            "accept": "image/png,image/jpeg",
            "capture": "environment",
        },
    )
    submit = SubmitField("Submit report")


class EquipmentForm(FlaskForm):
    """Admin: add a piece of gear to the registry."""

    name = StringField(
        "Item",
        validators=[DataRequired(), Length(max=150)],
        render_kw={"class": INPUT_CLASS, "placeholder": "e.g. LED Par Can"},
    )
    quantity = StringField(
        "Quantity",
        validators=[DataRequired(), Length(max=6)],
        render_kw={"class": INPUT_CLASS, "placeholder": "0"},
    )
    status = SelectField(
        "Status",
        choices=[],  # filled in by the route from Equipment's constants
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    submit = SubmitField("Add item")


class ProfileForm(FlaskForm):
    """Member: the details shown on the members page."""

    firstname = StringField(
        "First name",
        validators=[DataRequired(), Length(max=50)],
        render_kw={"class": INPUT_CLASS},
    )
    lastname = StringField(
        "Last name",
        validators=[DataRequired(), Length(max=50)],
        render_kw={"class": INPUT_CLASS},
    )
    email = EmailField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=120)],
        render_kw={"class": INPUT_CLASS},
    )
    birthday = DateField(
        "Birthday",
        validators=[Optional()],
        render_kw={"class": INPUT_CLASS},
    )
    phone_number = StringField(
        "Contact number",
        validators=[Optional(), Length(max=30)],
        render_kw={"class": INPUT_CLASS, "placeholder": "+63 9XX XXX XXXX"},
    )
    location = SelectField(
        "Satellite",
        choices=[(location, location) for location in LOCATIONS],
        validators=[DataRequired()],
        render_kw={"class": INPUT_CLASS},
    )
    submit = SubmitField("Save details")


class AvatarForm(FlaskForm):
    """Member: upload or replace the profile picture."""

    photo = FileField(
        "Profile picture (PNG or JPG)",
        validators=[
            FileRequired("Choose a picture first."),
            FileAllowed(["png", "jpg", "jpeg"], "PNG and JPG images only."),
        ],
        render_kw={"class": INPUT_CLASS, "accept": "image/png,image/jpeg"},
    )
    submit = SubmitField("Upload picture")


class RemoveAvatarForm(FlaskForm):
    """Member: drop the profile picture and fall back to initials."""

    submit = SubmitField("Remove picture")


class PasswordForm(FlaskForm):
    """Choose a new password; used for first sign-in and later changes.

    No "current password" field: the member is already signed in, and new
    accounts arrive with the shared default password they were told about.
    """

    new_password = PasswordField(
        "New password",
        validators=[DataRequired(), Length(min=8, max=128)],
        render_kw={
            "class": INPUT_CLASS,
            "autocomplete": "new-password",
            "placeholder": "At least 8 characters",
        },
    )
    confirm_password = PasswordField(
        "Repeat new password",
        validators=[
            DataRequired(),
            EqualTo("new_password", message="The two passwords do not match."),
        ],
        render_kw={"class": INPUT_CLASS, "autocomplete": "new-password"},
    )
    submit = SubmitField("Update password")
