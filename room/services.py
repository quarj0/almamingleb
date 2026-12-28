from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from room.models import Block, Charge, ChatMessage, Choice, Circle, CircleMember, Going, Plan, Report, SeatHold, Student

YES = (Choice.LIKE, Choice.SUPER)


def age_of(dob, today=None):
    today = today or timezone.localdate()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def blocked(a: Student, b: Student) -> bool:
    return Block.objects.filter(student=a, other=b).exists() or Block.objects.filter(student=b, other=a).exists()


def mutual(a: Student, b: Student) -> bool:
    mine = Choice.objects.filter(student=a, other=b, decision__in=YES).exists()
    theirs = Choice.objects.filter(student=b, other=a, decision__in=YES).exists()
    return mine and theirs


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
    if not mutual(sender, recipient):
        return {"ok": False, "error": "Messages open after you both say yes."}
    since = timezone.now() - timedelta(seconds=60)
    if ChatMessage.objects.filter(sender=sender, at__gte=since).count() >= 8:
        return {"ok": False, "error": "Slow down. Wait a minute before sending more."}
    if kind == ChatMessage.TEXT and not body:
        return {"ok": False, "error": "Write something first."}
    if kind != ChatMessage.TEXT and not media:
        return {"ok": False, "error": "Attach the photo or voice note."}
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
        student.super_on = timezone.localdate()
        student.save(update_fields=["super_on"])
    Choice.objects.update_or_create(student=student, other=other, defaults={"decision": decision})
    matched = decision != Choice.PASS and mutual(student, other)
    return {"ok": True, "match": matched}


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
