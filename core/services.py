from django.db.models import Count, Q
from django.utils import timezone
from datetime import timedelta

from accounts.models import User
from attendance.models import AttendanceRecord
from leave_management.models import LeaveApplication
from sessions_app.models import Session


def build_streak_meta(streak, role_label):
    if streak >= 10:
        return {
            "tier": "Legend Run",
            "summary": f"{role_label} streak is blazing. You are in the top consistency band.",
            "next_goal": "Keep the streak alive every day.",
        }
    if streak >= 5:
        return {
            "tier": "On Fire",
            "summary": f"{role_label} momentum is strong and clearly visible.",
            "next_goal": f"Reach a 10-day streak to unlock Legend Run status.",
        }
    if streak >= 3:
        return {
            "tier": "Rising",
            "summary": f"{role_label} consistency is building nicely.",
            "next_goal": f"Reach a 5-day streak to move into On Fire mode.",
        }
    if streak >= 1:
        return {
            "tier": "Warm Start",
            "summary": f"{role_label} streak has started. Keep going to build momentum.",
            "next_goal": f"Reach a 3-day streak to enter Rising mode.",
        }
    return {
        "tier": "Ready",
        "summary": f"Start the next {role_label.lower()} action to begin your streak.",
        "next_goal": "Complete one successful action to start your streak.",
    }


def student_accessible_sessions(student):
    return Session.objects.all()


def calculate_student_attendance_rate(student):
    total_sessions = student_accessible_sessions(student).count()
    if total_sessions == 0:
        return 0
    present_count = AttendanceRecord.objects.filter(
        student=student,
        status__in=[AttendanceRecord.PRESENT, AttendanceRecord.LATE],
    ).count()
    return round((present_count / total_sessions) * 100, 1)


def calculate_student_current_streak(student):
    session_ids = list(
        student_accessible_sessions(student)
        .order_by("-session_date", "-start_time")
        .values_list("id", flat=True)
    )
    attendance_lookup = set(
        AttendanceRecord.objects.filter(
            student=student,
            status__in=[AttendanceRecord.PRESENT, AttendanceRecord.LATE],
        ).values_list("session_id", flat=True)
    )

    streak = 0
    for session_id in session_ids:
        if session_id in attendance_lookup:
            streak += 1
            continue
        if streak > 0:
            break
    return streak


def calculate_teacher_current_streak(teacher):
    session_dates = list(
        Session.objects.filter(teacher=teacher)
        .order_by("-session_date")
        .values_list("session_date", flat=True)
        .distinct()
    )
    if not session_dates:
        return 0

    streak = 1
    previous_date = session_dates[0]
    for session_date in session_dates[1:]:
        if previous_date - session_date == timedelta(days=1):
            streak += 1
            previous_date = session_date
            continue
        break
    return streak


def teacher_dashboard_metrics(teacher):
    now = timezone.localtime()
    sessions = Session.objects.filter(teacher=teacher)
    active_sessions = [
        session for session in sessions if session.starts_at <= now <= session.ends_at
    ]
    current_streak = calculate_teacher_current_streak(teacher)
    return {
        "total_sessions": sessions.count(),
        "active_sessions": len(active_sessions),
        "attendance_events": AttendanceRecord.objects.filter(session__teacher=teacher).count(),
        "pending_leaves": LeaveApplication.objects.filter(
            teacher=teacher,
            status=LeaveApplication.PENDING,
        ).count(),
        "late_entries": AttendanceRecord.objects.filter(
            session__teacher=teacher,
            status=AttendanceRecord.LATE,
        ).count(),
        "current_streak": current_streak,
        "streak_meta": build_streak_meta(current_streak, "Teacher"),
    }


def student_dashboard_metrics(student):
    records = AttendanceRecord.objects.filter(student=student)
    current_streak = calculate_student_current_streak(student)
    return {
        "attendance_rate": calculate_student_attendance_rate(student),
        "teacher_count": User.objects.filter(role=User.TEACHER, is_superuser=False).count(),
        "sessions_joined": records.filter(
            status__in=[AttendanceRecord.PRESENT, AttendanceRecord.LATE]
        ).count(),
        "late_entries": records.filter(status=AttendanceRecord.LATE).count(),
        "current_streak": current_streak,
        "streak_meta": build_streak_meta(current_streak, "Student"),
        "pending_leaves": LeaveApplication.objects.filter(
            student=student,
            status=LeaveApplication.PENDING,
        ).count(),
    }


def session_history_with_counts(teacher):
    return Session.objects.filter(teacher=teacher).annotate(
        attendance_total=Count("attendance_records"),
        late_total=Count(
            "attendance_records",
            filter=Q(attendance_records__status=AttendanceRecord.LATE),
        ),
    )
