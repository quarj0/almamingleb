from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from room.catalog import CIRCLES, PLANS
from room.models import (
    Block,
    Charge,
    ChatMessage,
    Choice,
    Circle,
    CircleMember,
    DayCounter,
    EventMark,
    Going,
    Plan,
    ProfileView,
    Report,
    Save,
    SeatHold,
    Student,
    ThreadFlag,
)

YES = (Choice.LIKE, Choice.SUPER)
FREE_CAP = 20
PLUS_CAP = 80
PREMIUM_CAP = 200


def age_of(dob, today=None):
    today = today or timezone.localdate()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def blocked(a: Student, b: Student) -> bool:
    return Block.objects.filter(student=a, other=b).exists() or Block.objects.filter(student=b, other=a).exists()


def mutual(a: Student, b: Student) -> bool:
    mine = Choice.objects.filter(student=a, other=b, decision__in=YES).exists()
    theirs = Choice.objects.filter(student=b, other=a, decision__in=YES).exists()
    return mine and theirs


def marked_each_other(a: Student, b: Student) -> bool:
    return EventMark.objects.filter(source=a, target=b).exists() and EventMark.objects.filter(source=b, target=a).exists()


def can_talk(a: Student, b: Student) -> bool:
    return mutual(a, b) or marked_each_other(a, b)


def public_student(student: Student):
    return {
        "id": str(student.id),
        "username": student.user.username,
        "name": student.name,
        "university": student.university,
        "course": student.course,
        "year": student.year,
        "age": age_of(student.dob) if student.dob else 0,
        "gender": student.gender,
        "about": student.about,
        "passions": student.passions or [],
        "lookingFor": student.looking_for,
        "prompt": student.prompt,
        "answer": student.answer,
        "photo": student.photo or None,
        "tone": student.tone,
    }


def me_payload(student: Student):
    return {
        **public_student(student),
        "email": student.user.email,
        "onboarded": student.onboarded,
        "plus": student.has_plus(),
        "premium": student.has_premium(),
        "plusUntil": student.plus_until.isoformat() if student.plus_until else None,
        "premiumUntil": student.premium_until.isoformat() if student.premium_until else None,
        "hostedMonth": student.hosted_month,
        "hostedWeek": student.hosted_on.isoformat() if student.hosted_on else "",
        "circleMonth": student.circle_month,
        "sound": student.sound,
        "emailNotices": student.email_notices or {},
        "pushNotices": student.push_notices or {},
    }


def thread_copy(a: Student, b: Student):
    messages = ChatMessage.objects.filter(sender__in=[a, b], recipient__in=[a, b]).order_by("at")[:100]
    lines = []
    for message in messages:
        if {message.sender_id, message.recipient_id} != {a.id, b.id}:
            continue
        lines.append(
            {
                "fromId": str(message.sender_id),
                "body": message.body,
                "at": message.at.isoformat(),
                "kind": message.kind,
            }
        )
    return lines


def send_message(sender: Student, recipient: Student, *, body, kind, media, duration_ms):
    if sender.id == recipient.id:
        return {"ok": False, "error": "Pick someone else."}
    if blocked(sender, recipient):
        return {"ok": False, "error": "This conversation is closed."}
    if not can_talk(sender, recipient):
        return {"ok": False, "error": "Messages open after you both say yes."}
    since = timezone.now() - timedelta(seconds=60)
    if ChatMessage.objects.filter(sender=sender, at__gte=since).count() >= 8:
        return {"ok": False, "error": "Slow down. Wait a minute before sending more."}
    if kind == ChatMessage.TEXT and not body:
        return {"ok": False, "error": "Write something first."}
    if kind != ChatMessage.TEXT and not media:
        return {"ok": False, "error": "Attach the photo or voice note."}
    if kind == "image" and media and len(media) > 500_000:
        return {"ok": False, "error": "Use a smaller photo."}
    if media and len(media) > 2_000_000:
        return {"ok": False, "error": "That file is too large."}
    message = ChatMessage.objects.create(
        sender=sender,
        recipient=recipient,
        body=body or ("Voice note" if kind == ChatMessage.AUDIO else "Photo"),
        kind=kind,
        media=media or "",
        duration_ms=duration_ms,
    )
    return {"ok": True, "id": str(message.id)}


def choose(student: Student, other: Student, decision: str):
    if student.id == other.id:
        return {"ok": False, "error": "Pick someone else."}
    if decision not in {Choice.LIKE, Choice.PASS, Choice.SUPER}:
        return {"ok": False, "error": "That is not a choice."}
    if decision == Choice.SUPER:
        if not student.has_premium():
            return {"ok": False, "error": "A priority introduction is part of Alma Premium."}
        if student.super_on == timezone.localdate():
            return {"ok": False, "error": "Premium includes one priority introduction a day."}
    existing = Choice.objects.filter(student=student, other=other).first()
    if not existing:
        today = timezone.localdate()
        counter, _ = DayCounter.objects.get_or_create(student=student, day=today)
        cap = PREMIUM_CAP if student.has_premium() else PLUS_CAP if student.has_plus() else FREE_CAP
        if counter.choices >= cap:
            return {"ok": False, "limited": True, "error": "That is the list for today."}
        counter.choices += 1
        counter.save(update_fields=["choices"])
    if decision == Choice.SUPER:
        student.super_on = timezone.localdate()
        student.save(update_fields=["super_on"])
    Choice.objects.update_or_create(student=student, other=other, defaults={"decision": decision})
    matched = decision != Choice.PASS and mutual(student, other)
    return {"ok": True, "match": matched, "limited": False}


def file_report(student: Student, other: Student, reason: str, note: str):
    if not reason.strip():
        return {"ok": False, "error": "Choose a reason."}
    report = Report.objects.create(
        student=student,
        other=other,
        reason=reason.strip()[:80],
        note=note.strip(),
        thread=thread_copy(student, other),
    )
    Block.objects.get_or_create(student=student, other=other)
    return {"ok": True, "id": str(report.id)}


def host_plan(student: Student, data: dict):
    if not student.has_plus():
        return {"ok": False, "error": "Hosting a plan is part of Alma Plus."}
    today = timezone.localdate()
    month = today.strftime("%Y-%m")
    if student.has_premium():
        if student.hosted_on and (today - student.hosted_on).days < 7:
            return {"ok": False, "error": "Premium can host one plan a week."}
    elif student.hosted_month == month:
        return {"ok": False, "error": "You can host one plan this month."}
    title = (data.get("title") or "").strip()
    when = (data.get("when") or "").strip()
    place = (data.get("place") or "").strip()
    lit = (data.get("lit") or "").strip()
    leave = (data.get("leave") or "").strip()
    if not all([title, when, place, lit, leave]):
        return {"ok": False, "error": "Add a time, a real place, the lit meeting point, and how someone can leave early."}
    try:
        spots = int(data.get("spots") or 8)
    except (TypeError, ValueError):
        spots = 8
    spots = min(20, max(4, spots))
    with transaction.atomic():
        plan = Plan.objects.create(
            host=student,
            title=title,
            campus=student.university,
            when_label=when,
            place=place,
            lit=lit,
            leave_by=leave,
            kind=(data.get("kind") or "Hangout").strip() or "Hangout",
            spots=spots,
        )
        Going.objects.create(plan=plan, student=student)
        student.hosted_month = month
        student.hosted_on = today
        student.save(update_fields=["hosted_month", "hosted_on"])
    return {"ok": True, "id": str(plan.id)}


def toggle_going(student: Student, plan: Plan):
    existing = Going.objects.filter(plan=plan, student=student)
    if existing.exists():
        existing.delete()
        SeatHold.objects.filter(plan=plan, student=student).delete()
        return {"ok": True, "going": False}
    if plan.plus_only and not student.has_plus():
        return {"ok": False, "error": "Smaller rooms are part of Alma Plus."}
    if plan.opens_on and plan.opens_on > timezone.localdate() and not student.has_plus():
        return {"ok": False, "error": "Next week opens to everyone tomorrow."}
    used = plan.rsvps.count()
    remaining = plan.spots - used
    if remaining <= 0:
        return {"ok": False, "error": "Every seat is spoken for."}
    now = timezone.now()
    blocking = SeatHold.objects.filter(plan=plan, until__gt=now).exclude(student=student).exists()
    if blocking and remaining <= 1:
        return {"ok": False, "error": "The last seat is held for an hour."}
    Going.objects.create(plan=plan, student=student)
    held_until = None
    if student.has_plus() and remaining <= 2:
        held_until = now + timedelta(hours=1)
        SeatHold.objects.update_or_create(plan=plan, student=student, defaults={"until": held_until})
    return {"ok": True, "going": True, "heldUntil": held_until.isoformat() if held_until else None}


def start_circle(student: Student, data: dict):
    if not student.has_premium():
        return {"ok": False, "error": "Starting a circle is part of Alma Premium."}
    month = timezone.localdate().strftime("%Y-%m")
    if student.circle_month == month:
        return {"ok": False, "error": "You can start one circle this month."}
    title = (data.get("title") or "").strip()
    detail = (data.get("detail") or "").strip()
    subject = (data.get("subject") or "").strip()
    if not all([title, detail, subject]):
        return {"ok": False, "error": "Name the circle, who it is for, and the subject."}
    with transaction.atomic():
        circle = Circle.objects.create(
            host=student,
            title=title,
            detail=detail,
            subject=subject,
            campus=student.university,
        )
        CircleMember.objects.create(circle=circle, student=student)
        student.circle_month = month
        student.save(update_fields=["circle_month"])
    return {"ok": True, "id": str(circle.id)}


def join_circle(student: Student, circle: Circle):
    if not student.has_plus():
        return {"ok": False, "error": "Joining a circle is part of Alma Plus."}
    membership = CircleMember.objects.filter(circle=circle, student=student)
    if membership.exists():
        membership.delete()
        return {"ok": True, "joined": False}
    CircleMember.objects.create(circle=circle, student=student)
    return {"ok": True, "joined": True}


def grant_plan(student: Student, plan: str):
    now = timezone.now()
    period = timedelta(days=30)
    if plan == Charge.PREMIUM:
        base = student.premium_until if student.premium_until and student.premium_until > now else now
        student.premium_until = base + period
        plus_base = student.plus_until if student.plus_until and student.plus_until > now else now
        student.plus_until = student.premium_until if student.premium_until > plus_base else plus_base
        student.save(update_fields=["premium_until", "plus_until"])
        return
    base = student.plus_until if student.plus_until and student.plus_until > now else now
    student.plus_until = base + period
    student.save(update_fields=["plus_until"])


def session_payload(student: Student):
    ensure_catalog()
    today = timezone.localdate()
    blocked_ids = set(Block.objects.filter(student=student).values_list("other_id", flat=True))
    blocked_ids.update(Block.objects.filter(other=student).values_list("student_id", flat=True))
    others = [
        person
        for person in Student.objects.select_related("user").exclude(id=student.id).filter(onboarded=True)
        if person.id not in blocked_ids
    ]
    others.sort(key=lambda person: (0 if person.boosted_on == today else 1, person.name.lower()))
    yes = (Choice.LIKE, Choice.SUPER)
    likes = [str(row.other_id) for row in Choice.objects.filter(student=student, decision__in=yes)]
    like_set = set(likes)
    passes = [str(row.other_id) for row in Choice.objects.filter(student=student, decision=Choice.PASS)]
    recent_passes = [
        str(row.other_id)
        for row in Choice.objects.filter(student=student, decision=Choice.PASS).order_by("-at")[:5]
    ]
    incoming_ids = [str(row.student_id) for row in Choice.objects.filter(other=student, decision__in=yes)]
    incoming_set = set(incoming_ids)
    messages = []
    for message in ChatMessage.objects.filter(Q(sender=student) | Q(recipient=student)).order_by("at"):
        other = message.recipient_id if message.sender_id == student.id else message.sender_id
        messages.append(
            {
                "id": str(message.id),
                "withId": str(other),
                "fromId": str(message.sender_id),
                "body": message.body,
                "at": message.at.isoformat(),
                "kind": message.kind,
                "media": message.media or None,
                "durationMs": message.duration_ms,
            }
        )
    flags = list(ThreadFlag.objects.filter(student=student))
    reports = [
        {
            "personId": str(report.other_id),
            "reason": report.reason,
            "note": report.note,
            "at": report.at.isoformat(),
            "thread": report.thread,
        }
        for report in Report.objects.filter(student=student).order_by("-at")
    ]
    cap = PREMIUM_CAP if student.has_premium() else PLUS_CAP if student.has_plus() else FREE_CAP
    counter = DayCounter.objects.filter(student=student, day=today).first()
    hosted = [
        {
            "id": str(plan.id),
            "title": plan.title,
            "campus": plan.campus,
            "when": plan.when_label,
            "place": plan.place,
            "lit": plan.lit,
            "leave": plan.leave_by,
            "kind": plan.kind,
            "spots": plan.spots,
            "hostId": str(plan.host_id) if plan.host_id else "",
        }
        for plan in Plan.objects.filter(catalog=False).order_by("title")
    ]
    started = []
    for circle in Circle.objects.filter(catalog=False).prefetch_related("memberships").order_by("title"):
        started.append(
            {
                "id": str(circle.id),
                "title": circle.title,
                "detail": circle.detail,
                "hostId": str(circle.host_id) if circle.host_id else "",
                "campus": circle.campus,
                "subject": circle.subject,
                "members": [str(row.student_id) for row in circle.memberships.all()],
            }
        )
    show_names = student.has_plus()
    plan_board = []
    for plan in Plan.objects.prefetch_related("rsvps").order_by("title"):
        attendee_ids = [str(row.student_id) for row in plan.rsvps.all()]
        plan_board.append(
            {
                "id": plan.slug or str(plan.id),
                "title": plan.title,
                "campus": plan.campus,
                "when": plan.when_label,
                "place": plan.place,
                "lit": plan.lit,
                "leave": plan.leave_by,
                "kind": plan.kind,
                "spots": plan.spots,
                "detail": plan.detail or plan.leave_by,
                "week": "next" if plan.opens_on and plan.opens_on > today else "this",
                "phase": plan.phase or "open",
                "plusOnly": plan.plus_only,
                "attendees": attendee_ids if show_names or (plan.phase == "after" and str(student.id) in attendee_ids) else [],
                "count": len(attendee_ids),
                "hostId": str(plan.host_id) if plan.host_id else "",
            }
        )
    circle_board = []
    for circle in Circle.objects.prefetch_related("memberships").order_by("title"):
        member_ids = [str(row.student_id) for row in circle.memberships.all()]
        circle_board.append(
            {
                "id": circle.slug or str(circle.id),
                "title": circle.title,
                "detail": circle.detail,
                "members": member_ids if show_names else [],
                "count": len(member_ids),
                "hostId": str(circle.host_id) if circle.host_id else "",
                "campus": circle.campus,
                "subject": circle.subject,
            }
        )
    now = timezone.now()
    holds = [
        {
            "planId": hold.plan.slug or str(hold.plan_id),
            "personId": str(hold.student_id),
            "until": hold.until.isoformat(),
        }
        for hold in SeatHold.objects.filter(until__gt=now).select_related("plan")
    ]
    marks = [
        {
            "planId": mark.plan.slug or str(mark.plan_id),
            "fromId": str(mark.source_id),
            "toId": str(mark.target_id),
        }
        for mark in EventMark.objects.filter(Q(source=student) | Q(target=student)).select_related("plan")
    ]
    received = ProfileView.objects.filter(person=student, quiet=False).order_by("-at")
    views = [
        {"personId": str(row.viewer_id) if student.has_plus() else "", "at": row.at.isoformat()}
        for row in received
    ]
    footprints = [
        {"personId": str(row.person_id), "at": row.at.isoformat()}
        for row in ProfileView.objects.filter(viewer=student, quiet=False).order_by("-at")
    ]
    saved_rows = list(Save.objects.filter(other=student))
    super_rows = list(Choice.objects.filter(other=student, decision=Choice.SUPER))
    mutual_ids = [person_id for person_id in likes if person_id in incoming_set]
    marked_ids = set(EventMark.objects.filter(source=student).values_list("target_id", flat=True))
    for other_id in EventMark.objects.filter(target=student, source_id__in=marked_ids).values_list("source_id", flat=True):
        person_id = str(other_id)
        if person_id not in mutual_ids:
            mutual_ids.append(person_id)
    return {
        "ok": True,
        "me": me_payload(student),
        "people": [public_student(person) for person in others],
        "likes": likes,
        "passes": passes,
        "mutuals": mutual_ids,
        "saved": [str(row.other_id) for row in Save.objects.filter(student=student)],
        "blocked": [str(item) for item in blocked_ids],
        "messages": messages,
        "going": [plan.slug or str(plan.id) for plan in Plan.objects.filter(rsvps__student=student)],
        "circles": [circle.slug or str(circle.id) for circle in Circle.objects.filter(memberships__student=student)],
        "muted": [str(flag.other_id) for flag in flags if flag.muted],
        "archived": [str(flag.other_id) for flag in flags if flag.archived],
        "reports": reports,
        "admirers": incoming_ids if student.has_plus() else [],
        "admirerCount": len([person_id for person_id in incoming_ids if person_id not in like_set]),
        "savedBy": [str(row.student_id) for row in saved_rows] if student.has_premium() else [],
        "savedCount": len(saved_rows),
        "supers": [str(row.student_id) for row in super_rows] if student.has_plus() else [],
        "superCount": len(super_rows),
        "views": views,
        "footprints": footprints,
        "hosted": hosted,
        "started": started,
        "planBoard": plan_board,
        "circleBoard": circle_board,
        "holds": holds,
        "marks": marks,
        "swipeBudget": max(0, cap - (counter.choices if counter else 0)),
        "swipeDay": today.isoformat(),
        "boostedDay": student.boosted_on.isoformat() if student.boosted_on else "",
        "superDay": student.super_on.isoformat() if student.super_on else "",
        "rewindsDay": today.isoformat() if counter else "",
        "rewindsUsed": counter.rewinds if counter else 0,
        "lastPass": recent_passes[0] if recent_passes else None,
        "passStack": recent_passes,
    }


def ensure_catalog():
    tomorrow = timezone.localdate() + timedelta(days=1)
    for item in PLANS:
        defaults = {key: value for key, value in item.items() if key not in {"slug", "next_week"}}
        defaults["catalog"] = True
        defaults["opens_on"] = tomorrow if item.get("next_week") else None
        Plan.objects.update_or_create(slug=item["slug"], defaults=defaults)
    for item in CIRCLES:
        Circle.objects.update_or_create(
            slug=item["slug"],
            defaults={"title": item["title"], "detail": item["detail"], "subject": item["subject"], "catalog": True},
        )


def rewind(student: Student):
    if not student.has_plus():
        return {"ok": False, "error": "Rewind is part of Alma Plus."}
    today = timezone.localdate()
    counter, _ = DayCounter.objects.get_or_create(student=student, day=today)
    allowance = 5 if student.has_premium() else 1
    if counter.rewinds >= allowance:
        return {"ok": False, "error": "Five rewinds are used today." if student.has_premium() else "Plus includes one rewind a day."}
    last = Choice.objects.filter(student=student, decision=Choice.PASS).order_by("-at").first()
    if not last:
        return {"ok": False, "error": "Nothing to bring back."}
    person_id = str(last.other_id)
    last.delete()
    counter.rewinds += 1
    counter.save(update_fields=["rewinds"])
    return {"ok": True, "personId": person_id}


def boost(student: Student):
    if not student.has_plus():
        return {"ok": False, "error": "An evening boost is part of Alma Plus."}
    today = timezone.localdate()
    if student.boosted_on == today:
        return {"ok": False, "error": "You are already first in line until midnight."}
    student.boosted_on = today
    student.save(update_fields=["boosted_on"])
    return {"ok": True}


def toggle_save(student: Student, other: Student):
    saved = Save.objects.filter(student=student, other=other)
    if saved.exists():
        saved.delete()
        return {"ok": True, "saved": False}
    Save.objects.create(student=student, other=other)
    return {"ok": True, "saved": True}


def record_view(viewer: Student, other: Student):
    if viewer.id == other.id:
        return {"ok": True}
    quiet = viewer.has_premium()
    view, created = ProfileView.objects.get_or_create(viewer=viewer, person=other, defaults={"quiet": quiet})
    if not created and view.quiet != quiet:
        view.quiet = quiet
        view.save(update_fields=["quiet"])
    return {"ok": True, "quiet": quiet}


def mark_person(student: Student, plan: Plan, other: Student):
    if plan.phase != "after":
        return {"ok": False, "error": "That window has closed."}
    went = Going.objects.filter(plan=plan, student=student).exists()
    if not went:
        return {"ok": False, "error": "Only people who went can mark someone."}
    other_went = Going.objects.filter(plan=plan, student=other).exists()
    if not other_went or other.id == student.id:
        return {"ok": False, "error": "Pick someone who was there."}
    EventMark.objects.update_or_create(plan=plan, source=student, defaults={"target": other})
    mutual_mark = EventMark.objects.filter(plan=plan, source=other, target=student).exists()
    if mutual_mark and not ChatMessage.objects.filter(sender__in=[student, other], recipient__in=[student, other]).exists():
        ChatMessage.objects.create(
            sender=other,
            recipient=student,
            body="We both marked each other after the plan. Tell me one true thing about the evening.",
            kind=ChatMessage.TEXT,
        )
    return {"ok": True, "mutual": mutual_mark}


def set_thread_flag(student: Student, other: Student, field: str):
    flag, _ = ThreadFlag.objects.get_or_create(student=student, other=other)
    current = getattr(flag, field)
    setattr(flag, field, not current)
    flag.save(update_fields=[field])
    return {"ok": True, field: not current}


def cancel_plan(student: Student):
    now = timezone.now()
    student.plus_until = now
    student.premium_until = now
    student.boosted_on = None
    student.save(update_fields=["plus_until", "premium_until", "boosted_on"])
    return {"ok": True, "error": None, "note": "The plan is off. A Paystack charge already taken is not refunded."}
