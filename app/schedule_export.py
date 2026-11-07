"""Excel workbooks for the admin lighting schedule.

The app keeps roster data deliberately focused on the three lighting roles. This
export presents those saved service slots in a print-friendly, satellite-by-date
layout that mirrors the ministry's paper schedule format without adding
non-lighting roles to the application model.
"""

from calendar import month_name
from collections import defaultdict
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.page import PageMargins

from app.constants import LOCATIONS
from app.models.schedule import ROLE_ASSIST, ROLE_LD, ROLE_OBSERVER


# Spreadsheet colours intentionally echo the supplied schedule reference.
BLACK = "000000"
DARK_GREEN = "1F4E1E"
MID_GREEN = "38761D"
LIGHT_GREEN = "D9EAD3"
SOFT_GREEN = "EEF6EA"
WHITE = "FFFFFF"
MUTED = "666666"

THIN_BLACK = Side(style="thin", color=BLACK)
TABLE_BORDER = Border(
    left=THIN_BLACK,
    right=THIN_BLACK,
    top=THIN_BLACK,
    bottom=THIN_BLACK,
)

TITLE_FONT = Font(name="Arial", size=16, bold=True, color=WHITE)
SUBTITLE_FONT = Font(name="Arial", size=9, italic=True, color=MUTED)
HEADER_FONT = Font(name="Arial", size=9, bold=True, color=WHITE)
LABEL_FONT = Font(name="Arial", size=9, bold=True, color=BLACK)
VALUE_FONT = Font(name="Arial", size=9, bold=False, color=BLACK)

TITLE_FILL = PatternFill("solid", fgColor=BLACK)
DATE_FILL = PatternFill("solid", fgColor=DARK_GREEN)
SLOT_FILL = PatternFill("solid", fgColor=MID_GREEN)
LABEL_FILL = PatternFill("solid", fgColor=LIGHT_GREEN)
VALUE_FILL = PatternFill("solid", fgColor=WHITE)
EMPTY_FILL = PatternFill("solid", fgColor=SOFT_GREEN)

ROLE_ROWS = (
    ("Service", None),
    ("Time", None),
    ("Light Director", ROLE_LD),
    ("Light Assist", ROLE_ASSIST),
    ("Observer", ROLE_OBSERVER),
)


def _display_location(location):
    """Match the compact satellite labels used on printed schedule boards."""
    label = (location or "Unassigned").strip()
    if label.upper().startswith("COG "):
        label = label[4:]
    return label.upper()


def _event_value(event, role):
    """Return a printable value for a saved event and its lighting role."""
    if event is None:
        return ""
    if role is None:
        return event.title or ""
    if role == "__time__":
        return event.starts_at.strftime("%I:%M %p").lstrip("0")

    assignment = event.assignment_for_role(role)
    if assignment is None or assignment.user is None:
        return "—"
    return assignment.user.full_name


def _set_cell(cell, value, *, fill, font, alignment=None):
    cell.value = value
    cell.fill = fill
    cell.font = font
    cell.border = TABLE_BORDER
    cell.alignment = alignment or Alignment(vertical="center", wrap_text=True)


def _table_events(events):
    """Return locations, dates, slot counts, and events arranged for printing."""
    by_location = defaultdict(lambda: defaultdict(list))
    for event in events:
        venue = (event.venue or "Unassigned").strip() or "Unassigned"
        by_location[venue][event.event_date].append(event)

    for day_events in by_location.values():
        for event_date, rows in day_events.items():
            day_events[event_date] = sorted(
                rows,
                key=lambda row: (row.starts_at, row.event_id),
            )

    dates = sorted(
        {event_date for by_day in by_location.values() for event_date in by_day}
    )
    slot_counts = {
        event_date: max(
            len(by_day.get(event_date, [])) for by_day in by_location.values()
        )
        for event_date in dates
    }

    locations = list(LOCATIONS)
    locations.extend(
        sorted(
            venue
            for venue in by_location
            if venue not in LOCATIONS
        )
    )
    return locations, dates, slot_counts, by_location


def build_schedule_workbook(events, year, month):
    """Build an in-memory ``.xlsx`` calendar for saved slots in one month."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = f"{month_name[month]} {year}"[:31]
    sheet.sheet_view.showGridLines = False
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.orientation = sheet.ORIENTATION_LANDSCAPE
    sheet.page_setup.paperSize = sheet.PAPERSIZE_A3
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    sheet.page_margins = PageMargins(
        left=0.2,
        right=0.2,
        top=0.35,
        bottom=0.35,
        header=0.15,
        footer=0.15,
    )

    locations, dates, slot_counts, events_by_location = _table_events(events)
    slot_total = sum(slot_counts.values())
    last_column = max(6, 2 + slot_total)

    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=last_column)
    title = sheet.cell(1, 1)
    title.value = f"LIGHTS TEAM {month_name[month].upper()} {year} SCHEDULE"
    title.fill = TITLE_FILL
    title.font = TITLE_FONT
    title.alignment = Alignment(horizontal="center", vertical="center")
    sheet.row_dimensions[1].height = 25

    sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=last_column)
    subtitle = sheet.cell(2, 1)
    subtitle.value = "Saved lighting service slots by satellite • Light Director, Light Assist, and Observer"
    subtitle.font = SUBTITLE_FONT
    subtitle.alignment = Alignment(horizontal="center", vertical="center")
    sheet.row_dimensions[2].height = 17

    sheet.column_dimensions["A"].width = 8
    sheet.column_dimensions["B"].width = 18
    for column in range(3, last_column + 1):
        sheet.column_dimensions[get_column_letter(column)].width = 22

    if not dates:
        sheet.merge_cells(start_row=4, start_column=1, end_row=4, end_column=last_column)
        empty = sheet.cell(4, 1)
        empty.value = f"No saved service slots for {month_name[month]} {year}."
        empty.fill = EMPTY_FILL
        empty.font = Font(name="Arial", size=11, bold=True, color=MUTED)
        empty.border = TABLE_BORDER
        empty.alignment = Alignment(horizontal="center", vertical="center")
        sheet.row_dimensions[4].height = 34
        sheet.print_area = f"A1:{get_column_letter(last_column)}4"
        return _save_workbook(workbook)

    row = 4
    for location in locations:
        date_header_row = row
        slot_header_row = row + 1
        first_detail_row = row + 2
        last_detail_row = first_detail_row + len(ROLE_ROWS) - 1

        # Prepare the full location strip before merging so Excel retains its
        # borders and fill around the vertical satellite name.
        for current_row in range(date_header_row, last_detail_row + 1):
            cell = sheet.cell(current_row, 1)
            _set_cell(
                cell,
                "",
                fill=TITLE_FILL,
                font=HEADER_FONT,
                alignment=Alignment(horizontal="center", vertical="center"),
            )
        sheet.merge_cells(
            start_row=date_header_row,
            start_column=1,
            end_row=last_detail_row,
            end_column=1,
        )
        location_cell = sheet.cell(date_header_row, 1)
        location_cell.value = _display_location(location)
        location_cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            textRotation=90,
            wrap_text=True,
        )

        _set_cell(
            sheet.cell(date_header_row, 2),
            "SERVICE DATE",
            fill=DATE_FILL,
            font=HEADER_FONT,
            alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
        )
        _set_cell(
            sheet.cell(slot_header_row, 2),
            "SERVICE SLOT",
            fill=SLOT_FILL,
            font=HEADER_FONT,
            alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
        )

        current_column = 3
        for event_date in dates:
            count = slot_counts[event_date]
            for column in range(current_column, current_column + count):
                _set_cell(
                    sheet.cell(date_header_row, column),
                    "",
                    fill=DATE_FILL,
                    font=HEADER_FONT,
                    alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
                )
            if count > 1:
                sheet.merge_cells(
                    start_row=date_header_row,
                    start_column=current_column,
                    end_row=date_header_row,
                    end_column=current_column + count - 1,
                )
            date_cell = sheet.cell(date_header_row, current_column)
            date_cell.value = event_date.strftime("%B %d")
            date_cell.alignment = Alignment(horizontal="center", vertical="center")

            day_events = events_by_location[location].get(event_date, [])
            for index in range(count):
                event = day_events[index] if index < len(day_events) else None
                slot_label = event.slot_label.upper() if event is not None else ""
                _set_cell(
                    sheet.cell(slot_header_row, current_column + index),
                    slot_label,
                    fill=SLOT_FILL if event is not None else EMPTY_FILL,
                    font=HEADER_FONT if event is not None else LABEL_FONT,
                    alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
                )
            current_column += count

        for offset, (label, role) in enumerate(ROLE_ROWS):
            detail_row = first_detail_row + offset
            _set_cell(
                sheet.cell(detail_row, 2),
                label.upper(),
                fill=LABEL_FILL,
                font=LABEL_FONT,
                alignment=Alignment(horizontal="center", vertical="center", wrap_text=True),
            )

            current_column = 3
            for event_date in dates:
                count = slot_counts[event_date]
                day_events = events_by_location[location].get(event_date, [])
                for index in range(count):
                    event = day_events[index] if index < len(day_events) else None
                    event_role = "__time__" if label == "Time" else role
                    value = _event_value(event, event_role)
                    _set_cell(
                        sheet.cell(detail_row, current_column + index),
                        value,
                        fill=VALUE_FILL if event is not None else EMPTY_FILL,
                        font=VALUE_FONT,
                        alignment=Alignment(
                            horizontal="center",
                            vertical="center",
                            wrap_text=True,
                        ),
                    )
                current_column += count
            sheet.row_dimensions[detail_row].height = 28

        sheet.row_dimensions[date_header_row].height = 22
        sheet.row_dimensions[slot_header_row].height = 22
        row = last_detail_row + 2

    sheet.freeze_panes = "C4"
    sheet.print_title_rows = "1:2"
    sheet.print_area = f"A1:{get_column_letter(last_column)}{row - 1}"
    return _save_workbook(workbook)


def _save_workbook(workbook):
    """Serialize an OpenPyXL workbook to a stream ready for Flask ``send_file``."""
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return output
