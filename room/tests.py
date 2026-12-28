import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from room.models import Charge, ChatMessage, Choice, DayCounter, Going, Plan, Student


def join(client, username, dob="2000-01-01"):
    response = client.post(
        "/api/room/join/",
        {"name": username.title(), "username": username, "email": f"{username}@campus.test", "password": "campus-pass-1", "dob": dob},
        format="json",
    )
    return response


class RoomApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_join_without_a_birthday_can_load_a_session(self):
        response = self.client.post(
            "/api/room/join/",
            {"name": "Ama Mensah", "username": "amalive", "email": "amalive@campus.test", "password": "campus-pass-1"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
        other = join(APIClient(), "kojo2").json()
        self.client.patch("/api/room/me/", {"university": "KNUST", "course": "Chemistry", "year": "Year 2", "dob": "2003-02-02"}, format="json")
        APIClient().credentials()
        second = APIClient()
        second.credentials(HTTP_AUTHORIZATION=f"Bearer {other['access']}")
        second.patch("/api/room/me/", {"university": "KNUST", "course": "Chemistry", "year": "Year 2", "dob": "2002-02-02"}, format="json")
        self.client.post(f"/api/room/people/{other['me']['id']}/choice/", {"decision": "like"}, format="json")
        second.post(f"/api/room/people/{response.json()['me']['id']}/choice/", {"decision": "like"}, format="json")
        session = self.client.get("/api/room/session/").json()
        self.assertIn(other["me"]["id"], session["mutuals"])
        self.assertTrue(session["me"]["onboarded"])
        board = {row["id"]: row for row in session["planBoard"]}
        self.assertIn("film-knust", board)
        self.assertNotIn("highlife", board)
        self.assertEqual(board["film-knust"]["attendees"], [])
        self.assertEqual(board["next-highlife"]["week"], "next")
        self.client.post("/api/room/plans/shore-after/going/", {}, format="json")
        after = {row["id"]: row for row in self.client.get("/api/room/session/").json()["planBoard"]}
        self.assertIn(session["me"]["id"], after["shore-after"]["attendees"])
        self.assertEqual(after["film-knust"]["attendees"], [])
        self.assertIn("cyber", {row["id"] for row in session["circleBoard"]})
        self.assertEqual(session["swipeBudget"], 19)
        self.assertEqual(session["hosted"], [])
        self.assertEqual(session["started"], [])
        self.assertEqual(session["admirerCount"], 0)
        response = join(self.client, "young", "2014-05-01")
        self.assertEqual(response.status_code, 400)
        self.assertIn("18", response.json()["error"])

    def test_messages_wait_for_both_and_then_slow_down(self):
        first = join(self.client, "ama").json()
        second = join(APIClient(), "kojo").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {first['access']}")
        other = APIClient()
        other.credentials(HTTP_AUTHORIZATION=f"Bearer {second['access']}")
        closed = self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "hello"}, format="json")
        self.assertEqual(closed.status_code, 400)
        self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "like"}, format="json")
        other.post(f"/api/room/people/{first['me']['id']}/choice/", {"decision": "like"}, format="json")
        opened = self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "hello"}, format="json")
        self.assertEqual(opened.status_code, 200)
        for number in range(7):
            self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": f"note {number}"}, format="json")
        flooded = self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "too many"}, format="json")
        self.assertEqual(flooded.status_code, 400)
        self.assertIn("Slow down", flooded.json()["error"])

    def test_report_keeps_the_thread_and_blocks(self):
        first = join(self.client, "efua").json()
        second = join(APIClient(), "yaw").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {first['access']}")
        other = APIClient()
        other.credentials(HTTP_AUTHORIZATION=f"Bearer {second['access']}")
        self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "like"}, format="json")
        other.post(f"/api/room/people/{first['me']['id']}/choice/", {"decision": "like"}, format="json")
        self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "meet me"}, format="json")
        reported = self.client.post(
            f"/api/room/people/{second['me']['id']}/report/",
            {"reason": "Harassment", "note": "Would not stop."},
            format="json",
        )
        self.assertTrue(reported.json()["ok"])
        kept = self.client.get("/api/room/reports/").json()["reports"][0]
        self.assertEqual(kept["thread"][0]["body"], "meet me")
        blocked = self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "again"}, format="json")
        self.assertEqual(blocked.status_code, 400)

    def test_plus_hosts_monthly_and_premium_starts_a_circle(self):
        joined = join(self.client, "akosua").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {joined['access']}")
        student = Student.objects.get(id=joined["me"]["id"])
        self.client.patch("/api/room/me/", {"university": "KNUST", "course": "Computer Science", "year": "Year 3"}, format="json")
        denied = self.client.post(
            "/api/room/plans/",
            {"title": "Lab hours", "when": "Friday 4pm", "place": "Library", "lit": "front steps", "leave": "Walk back with a friend"},
            format="json",
        )
        self.assertEqual(denied.status_code, 400)
        student.plus_until = timezone.now() + timedelta(days=10)
        student.save(update_fields=["plus_until"])
        hosted = self.client.post(
            "/api/room/plans/",
            {"title": "Lab hours", "when": "Friday 4pm", "place": "Library", "lit": "front steps", "leave": "Walk back with a friend"},
            format="json",
        )
        self.assertEqual(hosted.status_code, 201)
        again = self.client.post(
            "/api/room/plans/",
            {"title": "Another", "when": "Saturday", "place": "Hall", "lit": "gate", "leave": "Leave early"},
            format="json",
        )
        self.assertIn("one plan this month", again.json()["error"])
        circle = self.client.post("/api/room/circles/", {"title": "Compilers", "detail": "Evening reading", "subject": "Software"}, format="json")
        self.assertIn("Premium", circle.json()["error"])
        student.premium_until = timezone.now() + timedelta(days=10)
        student.save(update_fields=["premium_until"])
        started = self.client.post("/api/room/circles/", {"title": "Compilers", "detail": "Evening reading", "subject": "Software"}, format="json")
        self.assertEqual(started.status_code, 201)

    @override_settings(PAYSTACK_SECRET_KEY="sk_test_room")
    def test_paystack_webhook_turns_on_premium_once(self):
        joined = join(self.client, "kwame").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {joined['access']}")
        student = Student.objects.get(id=joined["me"]["id"])
        with patch("room.views.initialize_transaction", return_value={"ok": True, "authorization_url": "https://paystack.test/pay", "access_code": "x"}):
            checkout = self.client.post("/api/room/checkout/", {"plan": "premium", "phone": "0240000000"}, format="json")
        self.assertEqual(checkout.status_code, 200)
        reference = checkout.json()["reference"]
        body = json.dumps({"event": "charge.success", "data": {"reference": reference, "amount": 5900, "currency": "GHS"}}).encode()
        signature = hmac.new(b"sk_test_room", body, hashlib.sha512).hexdigest()
        paid = self.client.post("/api/room/paystack/webhook/", data=body, content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=signature)
        self.assertEqual(paid.status_code, 200)
        student.refresh_from_db()
        first_end = student.premium_until
        self.assertGreater(first_end, timezone.now())
        replay = self.client.post("/api/room/paystack/webhook/", data=body, content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=signature)
        self.assertTrue(replay.json()["duplicate"])
        student.refresh_from_db()
        self.assertEqual(student.premium_until, first_end)
        self.assertEqual(Charge.objects.get(reference=reference).status, Charge.PAID)
        bad = self.client.post("/api/room/paystack/webhook/", data=body, content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE="nope")
        self.assertEqual(bad.status_code, 401)

    def test_priority_introduction_is_premium_and_daily(self):
        first = join(self.client, "adwoa").json()
        second = join(APIClient(), "kofi").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {first['access']}")
        denied = self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "super"}, format="json")
        self.assertEqual(denied.status_code, 400)
        student = Student.objects.get(id=first["me"]["id"])
        student.premium_until = timezone.now() + timedelta(days=5)
        student.save(update_fields=["premium_until"])
        allowed = self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "super"}, format="json")
        self.assertTrue(allowed.json()["ok"])
        second_try = self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "super"}, format="json")
        self.assertEqual(second_try.status_code, 400)
        self.assertEqual(Choice.objects.filter(student=student, decision=Choice.SUPER).count(), 1)
        self.assertEqual(ChatMessage.objects.count(), 0)

    @override_settings(DEBUG=True)
    def test_password_reset_and_delete_replace_the_old_auth_api(self):
        joined = join(self.client, "esi").json()
        asked = self.client.post("/api/room/password/reset/", {"email": "esi@campus.test"}, format="json")
        self.assertTrue(asked.json()["ok"])
        code = asked.json()["code"]
        saved = self.client.post(
            "/api/room/password/reset/confirm/",
            {"email": "esi@campus.test", "code": code, "password": "campus-pass-2"},
            format="json",
        )
        self.assertTrue(saved.json()["ok"])
        signed = self.client.post("/api/room/login/", {"email": "esi@campus.test", "password": "campus-pass-2"}, format="json")
        self.assertEqual(signed.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {joined['access']}")
        wrong = self.client.post("/api/room/me/delete/", {"username": "nope"}, format="json")
        self.assertEqual(wrong.status_code, 400)
        gone = self.client.post("/api/room/me/delete/", {"username": "esi"}, format="json")
        self.assertTrue(gone.json()["ok"])
        self.assertFalse(Student.objects.filter(id=joined["me"]["id"]).exists())
        missing = self.client.get("/auth/login/")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(self.client.get("/payment/coin-packages/").status_code, 404)
        self.assertEqual(self.client.get("/account/swipe/like/").status_code, 404)
        self.assertEqual(self.client.get("/premium/").status_code, 404)
        self.assertEqual(self.client.get("/campus/events/").status_code, 404)

    def test_plus_tools_catalog_and_daily_limit(self):
        first = join(self.client, "yaa").json()
        second = join(APIClient(), "kwesi").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {first['access']}")
        other = APIClient()
        other.credentials(HTTP_AUTHORIZATION=f"Bearer {second['access']}")
        listed = self.client.get("/api/room/plans/").json()["plans"]
        self.assertTrue(any(plan["id"] == "film-knust" for plan in listed))
        self.assertTrue(any(circle["id"] == "cyber" for circle in self.client.get("/api/room/circles/").json()["circles"]))
        DayCounter.objects.create(student_id=first["me"]["id"], day=timezone.localdate(), choices=20)
        limited = self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "pass"}, format="json")
        self.assertTrue(limited.json()["limited"])
        student = Student.objects.get(id=first["me"]["id"])
        student.plus_until = timezone.now() + timedelta(days=3)
        student.save(update_fields=["plus_until"])
        DayCounter.objects.filter(student=student).update(choices=0)
        self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "pass"}, format="json")
        brought = self.client.post("/api/room/rewind/")
        self.assertTrue(brought.json()["ok"])
        again = self.client.post("/api/room/rewind/")
        self.assertIn("one rewind", again.json()["error"])
        self.assertTrue(self.client.post("/api/room/boost/").json()["ok"])
        self.assertEqual(self.client.post("/api/room/boost/").status_code, 400)
        self.client.post(f"/api/room/people/{second['me']['id']}/choice/", {"decision": "like"}, format="json")
        other.post(f"/api/room/people/{first['me']['id']}/choice/", {"decision": "like"}, format="json")
        self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "after the film"}, format="json")
        self.client.post(f"/api/room/people/{second['me']['id']}/thread/", {"action": "mute"}, format="json")
        inbox = self.client.get("/api/room/inbox/").json()["inbox"]
        self.assertTrue(inbox[0]["muted"])
        plan = Plan.objects.get(slug="shore-after")
        Going.objects.create(plan=plan, student_id=first["me"]["id"])
        Going.objects.create(plan=plan, student_id=second["me"]["id"])
        self.client.post(f"/api/room/plans/{plan.slug}/mark/", {"personId": second["me"]["id"]}, format="json")
        marked = other.post(f"/api/room/plans/{plan.slug}/mark/", {"personId": first["me"]["id"]}, format="json")
        self.assertTrue(marked.json()["mutual"])
        self.client.post("/api/room/billing/cancel/")
        student.refresh_from_db()
        self.assertFalse(student.has_plus())
        hidden = other.get("/api/room/insights/").json()
        self.assertEqual(hidden["admirers"], [])
        self.assertGreaterEqual(hidden["admirerCount"], 1)

    def test_mutual_mark_opens_a_chat_without_a_like(self):
        first = join(self.client, "ama3").json()
        second_client = APIClient()
        second = join(second_client, "kojo3").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {first['access']}")
        second_client.credentials(HTTP_AUTHORIZATION=f"Bearer {second['access']}")
        plan = "shore-after"
        self.client.post(f"/api/room/plans/{plan}/going/", {}, format="json")
        second_client.post(f"/api/room/plans/{plan}/going/", {}, format="json")
        blocked = self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "too soon"}, format="json")
        self.assertEqual(blocked.status_code, 400)
        self.client.post(f"/api/room/plans/{plan}/mark/", {"personId": second["me"]["id"]}, format="json")
        marked = second_client.post(f"/api/room/plans/{plan}/mark/", {"personId": first["me"]["id"]}, format="json")
        self.assertTrue(marked.json()["mutual"])
        sent = self.client.post("/api/room/messages/", {"personId": second["me"]["id"], "body": "The film was short."}, format="json")
        self.assertEqual(sent.status_code, 200)
        session = self.client.get("/api/room/session/").json()
        self.assertIn(second["me"]["id"], session["mutuals"])

    def test_a_huge_profile_photo_is_refused(self):
        joined = join(self.client, "ama4").json()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {joined['access']}")
        self.client.patch("/api/room/me/", {"university": "KNUST", "course": "Chemistry", "year": "Year 2", "dob": "2003-02-02"}, format="json")
        huge = self.client.patch("/api/room/me/", {"photo": "x" * 500_001}, format="json")
        self.assertEqual(huge.status_code, 400)
        self.assertIn("smaller photo", huge.json()["error"])
        kept = self.client.patch("/api/room/me/", {"photo": "data:image/jpeg;base64,abc"}, format="json")
        self.assertEqual(kept.status_code, 200)
