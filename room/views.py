import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from room.models import Charge, ChatMessage, Circle, PasswordReset, Plan, Student
from room.paystack import PRICES, initialize_transaction, signature_ok
from room.services import (
    age_of,
    blocked,
    choose,
    file_report,
    host_plan,
    join_circle,
    me_payload,
    public_student,
    send_message,
    start_circle,
    toggle_going,
    grant_plan,
)

User = get_user_model()


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def current_student(request):
    return Student.objects.select_related("user").filter(user=request.user).first()


class JoinView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        name = (request.data.get("name") or "").strip()
        username = (request.data.get("username") or "").strip().lower()
        email = (request.data.get("email") or "").strip().lower()
        password = request.data.get("password") or ""
        dob = request.data.get("dob") or ""
        if not all([name, username, email, password, dob]):
            return Response({"ok": False, "error": "Name, username, email, password, and date of birth are required."}, status=400)
        try:
            born = timezone.datetime.strptime(dob, "%Y-%m-%d").date()
        except ValueError:
            return Response({"ok": False, "error": "Use a real date of birth."}, status=400)
        if age_of(born) < 18:
            return Response({"ok": False, "error": "Alma is for students who are 18 or older."}, status=400)
        if User.objects.filter(username=username).exists() or User.objects.filter(email__iexact=email).exists():
            return Response({"ok": False, "error": "That username or email is already in use."}, status=400)
        user = User.objects.create_user(username=username, email=email, password=password)
        student = Student.objects.create(user=user, name=name, dob=born)
        return Response({"ok": True, "me": me_payload(student), **tokens_for(user)}, status=201)


class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        identity = (request.data.get("username") or request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        user = User.objects.filter(email__iexact=identity).first() if "@" in identity else None
        username = user.username if user else identity
        authed = authenticate(request, username=username, password=password)
        if not authed:
            return Response({"ok": False, "error": "Those details do not match."}, status=400)
        student = Student.objects.filter(user=authed).first()
        if not student:
            return Response({"ok": False, "error": "This account is not in the campus room."}, status=400)
        return Response({"ok": True, "me": me_payload(student), **tokens_for(authed)})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        student = current_student(request)
        if not student:
            return Response({"ok": False, "error": "This account is not in the campus room."}, status=404)
        return Response({"ok": True, "me": me_payload(student)})

    def patch(self, request):
        student = current_student(request)
        if not student:
            return Response({"ok": False, "error": "This account is not in the campus room."}, status=404)
        university = (request.data.get("university") or student.university).strip()
        course = (request.data.get("course") or student.course).strip()
        dob_raw = request.data.get("dob")
        if dob_raw:
            try:
                born = timezone.datetime.strptime(dob_raw, "%Y-%m-%d").date()
            except ValueError:
                return Response({"ok": False, "error": "Use a real date of birth."}, status=400)
            if age_of(born) < 18:
                return Response({"ok": False, "error": "Alma is for students who are 18 or older."}, status=400)
            student.dob = born
        if not university or not course or not student.dob:
            return Response({"ok": False, "error": "Campus, course, and date of birth are required."}, status=400)
        student.university = university
        student.course = course
        student.year = (request.data.get("year") or student.year or "Year 1").strip()
        student.gender = (request.data.get("gender") or student.gender).strip()
        student.looking_for = (request.data.get("lookingFor") or student.looking_for or "All").strip()
        if "about" in request.data:
            student.about = (request.data.get("about") or "").strip()
        if "prompt" in request.data:
            student.prompt = (request.data.get("prompt") or "").strip()
        if "answer" in request.data:
            student.answer = (request.data.get("answer") or "").strip()
        if "photo" in request.data:
            student.photo = request.data.get("photo") or ""
        student.onboarded = True
        student.save()
        return Response({"ok": True, "me": me_payload(student)})


class PeopleView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        me = current_student(request)
        if not me:
            return Response({"ok": False, "error": "Finish joining first."}, status=404)
        people = Student.objects.select_related("user").exclude(id=me.id).filter(onboarded=True)
        listed = [public_student(person) for person in people if not blocked(me, person)]
        return Response({"ok": True, "people": listed})


class ChoiceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, student_id):
        me = current_student(request)
        other = Student.objects.filter(id=student_id).first()
        if not me or not other:
            return Response({"ok": False, "error": "That student is not in this campus room."}, status=404)
        result = choose(me, other, request.data.get("decision") or "")
        return Response(result, status=200 if result["ok"] else 400)


class BlockView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, student_id):
        me = current_student(request)
        other = Student.objects.filter(id=student_id).first()
        if not me or not other:
            return Response({"ok": False, "error": "That student is not in this campus room."}, status=404)
        from room.models import Block

        Block.objects.get_or_create(student=me, other=other)
        return Response({"ok": True})


class ReportView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, student_id=None):
        if not student_id:
            return Response({"ok": False, "error": "Choose who you are reporting."}, status=400)
        me = current_student(request)
        other = Student.objects.filter(id=student_id).first()
        if not me or not other:
            return Response({"ok": False, "error": "That student is not in this campus room."}, status=404)
        result = file_report(me, other, request.data.get("reason") or "", request.data.get("note") or "")
        return Response(result, status=200 if result["ok"] else 400)

    def get(self, request):
        me = current_student(request)
        if not me:
            return Response({"ok": False, "error": "Finish joining first."}, status=404)
        reports = []
        for report in me.reports.select_related("other").order_by("-at"):
            reports.append(
                {
                    "id": str(report.id),
                    "personId": str(report.other_id),
                    "name": report.other.name,
                    "reason": report.reason,
                    "note": report.note,
                    "at": report.at.isoformat(),
                    "thread": report.thread,
                }
            )
        return Response({"ok": True, "reports": reports})


class MessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        me = current_student(request)
        other = Student.objects.filter(id=request.query_params.get("with") or "").first()
        if not me or not other:
            return Response({"ok": False, "error": "That conversation is not here."}, status=404)
        rows = ChatMessage.objects.filter(sender__in=[me, other], recipient__in=[me, other]).order_by("at")
        messages = []
        for message in rows:
            if {message.sender_id, message.recipient_id} != {me.id, other.id}:
                continue
            messages.append(
                {
                    "id": str(message.id),
                    "fromId": str(message.sender_id),
                    "body": message.body,
                    "at": message.at.isoformat(),
                    "kind": message.kind,
                    "media": message.media or None,
                    "durationMs": message.duration_ms,
                }
            )
        return Response({"ok": True, "messages": messages})

    def post(self, request):
        me = current_student(request)
        other = Student.objects.filter(id=request.data.get("personId") or "").first()
        if not me or not other:
            return Response({"ok": False, "error": "That student is not in this campus room."}, status=404)
        result = send_message(
            me,
            other,
            body=(request.data.get("body") or "").strip(),
            kind=request.data.get("kind") or ChatMessage.TEXT,
            media=request.data.get("media") or "",
            duration_ms=request.data.get("durationMs"),
        )
        return Response(result, status=200 if result["ok"] else 400)


class PlansView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        me = current_student(request)
        if not me:
            return Response({"ok": False, "error": "Finish joining first."}, status=404)
        plans = []
        for plan in Plan.objects.all().order_by("title"):
            plans.append(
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
                    "used": plan.rsvps.count(),
                    "plusOnly": plan.plus_only,
                    "opensOn": plan.opens_on.isoformat() if plan.opens_on else None,
                    "going": plan.rsvps.filter(student=me).exists(),
                }
            )
        return Response({"ok": True, "plans": plans})

    def post(self, request):
        me = current_student(request)
        if not me:
            return Response({"ok": False, "error": "Finish joining first."}, status=404)
        result = host_plan(me, request.data)
        return Response(result, status=201 if result["ok"] else 400)


class GoingView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, plan_id):
        me = current_student(request)
        plan = Plan.objects.filter(id=plan_id).first()
        if not me or not plan:
            return Response({"ok": False, "error": "That plan is no longer listed."}, status=404)
        result = toggle_going(me, plan)
        return Response(result, status=200 if result["ok"] else 400)


class CirclesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        me = current_student(request)
        if not me:
            return Response({"ok": False, "error": "Finish joining first."}, status=404)
        circles = []
        for circle in Circle.objects.all().order_by("title"):
            circles.append(
                {
                    "id": str(circle.id),
                    "title": circle.title,
                    "detail": circle.detail,
                    "campus": circle.campus,
                    "subject": circle.subject,
                    "count": circle.memberships.count(),
                    "joined": circle.memberships.filter(student=me).exists(),
                }
            )
        return Response({"ok": True, "circles": circles})

    def post(self, request):
        me = current_student(request)
        if not me:
            return Response({"ok": False, "error": "Finish joining first."}, status=404)
        result = start_circle(me, request.data)
        return Response(result, status=201 if result["ok"] else 400)


class JoinCircleView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, circle_id):
        me = current_student(request)
        circle = Circle.objects.filter(id=circle_id).first()
        if not me or not circle:
            return Response({"ok": False, "error": "That circle is not listed."}, status=404)
        result = join_circle(me, circle)
        return Response(result, status=200 if result["ok"] else 400)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        me = current_student(request)
        if not me:
            return Response({"ok": False, "error": "Finish joining first."}, status=404)
        plan = request.data.get("plan")
        if plan not in PRICES:
            return Response({"ok": False, "error": "Choose Alma Plus or Alma Premium."}, status=400)
        if not me.user.email:
            return Response({"ok": False, "error": "Add an email before paying."}, status=400)
        reference = uuid.uuid4().hex
        amount = PRICES[plan]
        charge = Charge.objects.create(
            reference=reference,
            student=me,
            plan=plan,
            amount_pesewas=amount,
            phone=(request.data.get("phone") or "").strip(),
        )
        callback = request.data.get("callbackUrl") or f"{settings.FRONTEND_URL.rstrip('/')}/campus/plus"
        started = initialize_transaction(
            email=me.user.email,
            amount=amount,
            reference=reference,
            callback_url=callback,
            metadata={"student_id": str(me.id), "plan": plan, "phone": charge.phone},
        )
        if not started["ok"]:
            charge.status = Charge.FAILED
            charge.save(update_fields=["status"])
            return Response(started, status=502)
        return Response({"ok": True, "reference": reference, "authorization_url": started["authorization_url"], "amount": amount, "currency": "GHS"})


class DeleteAccountView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        student = current_student(request)
        if not student:
            return Response({"ok": False, "error": "This account is not in the campus room."}, status=404)
        username = (request.data.get("username") or "").strip().lower()
        if username != student.user.username:
            return Response({"ok": False, "error": "Type your username exactly to confirm."}, status=400)
        student.user.delete()
        return Response({"ok": True})


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        if not email:
            return Response({"ok": False, "error": "Enter the email on the account."}, status=400)
        student = Student.objects.select_related("user").filter(user__email__iexact=email).first()
        payload = {"ok": True}
        if student:
            code = f"{secrets.randbelow(1_000_000):06d}"
            PasswordReset.objects.create(email=student.user.email, code=code, expires_at=timezone.now() + timedelta(minutes=15))
            if settings.DEBUG:
                payload["code"] = code
        return Response(payload)


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = (request.data.get("email") or "").strip().lower()
        code = (request.data.get("code") or "").strip()
        password = request.data.get("password") or ""
        reset = PasswordReset.objects.filter(email__iexact=email, code=code, used=False, expires_at__gt=timezone.now()).order_by("-id").first()
        user = User.objects.filter(email__iexact=email).first()
        if not reset or not user:
            return Response({"ok": False, "error": "That code is not valid."}, status=400)
        try:
            validate_password(password, user)
        except ValidationError as exc:
            return Response({"ok": False, "error": " ".join(exc.messages)}, status=400)
        user.set_password(password)
        user.save(update_fields=["password"])
        reset.used = True
        reset.save(update_fields=["used"])
        return Response({"ok": True})


class PaystackWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        if not signature_ok(request.body, request.headers.get("x-paystack-signature", "")):
            return Response({"ok": False, "error": "Invalid signature"}, status=401)
        event = request.data.get("event")
        data = request.data.get("data") or {}
        if event != "charge.success":
            return Response({"ok": True, "ignored": True})
        reference = data.get("reference") or ""
        with transaction.atomic():
            charge = Charge.objects.select_for_update().filter(reference=reference).first()
            if not charge:
                return Response({"ok": True, "ignored": True})
            if charge.status == Charge.PAID:
                return Response({"ok": True, "duplicate": True})
            if int(data.get("amount") or 0) != charge.amount_pesewas:
                charge.status = Charge.FAILED
                charge.save(update_fields=["status"])
                return Response({"ok": False, "error": "Amount does not match."}, status=400)
            if (data.get("currency") or "GHS") != "GHS":
                return Response({"ok": False, "error": "Currency does not match."}, status=400)
            grant_plan(charge.student, charge.plan)
            charge.status = Charge.PAID
            charge.paid_at = timezone.now()
            charge.save(update_fields=["status", "paid_at"])
        return Response({"ok": True})
