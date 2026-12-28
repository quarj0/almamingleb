from django.urls import path

from room.views import (
    BlockView,
    CheckoutView,
    ChoiceView,
    CirclesView,
    GoingView,
    JoinCircleView,
    JoinView,
    LoginView,
    MeView,
    MessagesView,
    PaystackWebhookView,
    PeopleView,
    PlansView,
    ReportView,
)

urlpatterns = [
    path("join/", JoinView.as_view()),
    path("login/", LoginView.as_view()),
    path("me/", MeView.as_view()),
    path("people/", PeopleView.as_view()),
    path("people/<uuid:student_id>/choice/", ChoiceView.as_view()),
    path("people/<uuid:student_id>/block/", BlockView.as_view()),
    path("people/<uuid:student_id>/report/", ReportView.as_view()),
    path("reports/", ReportView.as_view()),
    path("messages/", MessagesView.as_view()),
    path("plans/", PlansView.as_view()),
    path("plans/<uuid:plan_id>/going/", GoingView.as_view()),
    path("circles/", CirclesView.as_view()),
    path("circles/<uuid:circle_id>/join/", JoinCircleView.as_view()),
    path("checkout/", CheckoutView.as_view()),
    path("paystack/webhook/", PaystackWebhookView.as_view()),
]
