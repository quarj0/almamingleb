from django.conf import settings
from django.contrib.auth.decorators import login_required
from rest_framework.decorators import api_view
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from rest_framework.generics import UpdateAPIView
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.utils.http import urlsafe_base64_decode
from django.utils.translation import gettext_lazy as _
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Favorite, UserProfileViewers, UserProfile, Message
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_str
from rest_framework.generics import GenericAPIView
from django.utils import timezone
from django.shortcuts import get_object_or_404
import string
import random
from django.core.exceptions import ObjectDoesNotExist
from django.core.mail import send_mail
import dateutil.parser
from .serializers import (
    UserProfileSerializer,
    ProfileViewSerializer,
    FavoriteSerializer,
    CustomChangePasswordSerializer,
    CustomPasswordResetSerializer,
    MessageSerializer,
    UserRegistrationSerializer,
    EmailVerificationSerializer,
)


def generate_otp():
    return ''.join(random.choices(string.digits, k=6))


User = get_user_model()


class UserRegistrationView(APIView):
    def post(self, request, *args, **kwargs):
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            return Response({"message": "User created successfully. Check your email for the OTP."}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class EmailVerificationView(APIView):
    def post(self, request, *args, **kwargs):
        serializer = EmailVerificationSerializer(data=request.data)
        if serializer.is_valid():
            serializer.verify_email()
            return Response({"message": "Email verified successfully."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class NewOtpRequestView(APIView):
    def post(self, request, format=None):
        email = request.data.get('email')
        if not email:
            return Response({"error": "Email is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(email=email)
        except ObjectDoesNotExist:
            return Response({"error": "User with this email does not exist."}, status=status.HTTP_404_NOT_FOUND)

        # Generate and store OTP
        otp = generate_otp()
        request.session['otp'] = otp
        request.session['email'] = email
        request.session['otp_timestamp'] = timezone.now(
        ).isoformat()  # Save as ISO format string

        # Send OTP to user via email
        email_subject = 'Your OTP Code'
        email_message = f'Your OTP code is {otp}. It will expire in 5 minutes.'
        try:
            send_mail(email_subject, email_message,
                      settings.EMAIL_HOST_USER, [email])
            return Response({"message": "OTP has been sent to your email."}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": f"Failed to send OTP. Please try again. Error: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            username = request.data.get("username")
            password = request.data.get("password")

            if not username or not password:
                return Response({"error": "Username and password are required."}, status=status.HTTP_400_BAD_REQUEST)

            user = authenticate(request, username=username, password=password)

            if user is not None:
                if user.is_active:
                    login(request, user)
                    return Response({"message": "Login successful."}, status=status.HTTP_200_OK)
                else:
                    return Response({"error": "Your account is disabled."}, status=status.HTTP_400_BAD_REQUEST)
            else:
                return Response({"error": "Invalid username or password."}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"error": f"Something went wrong: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"message": "Logout successful"}, status=status.HTTP_200_OK)


class PasswordResetView(GenericAPIView):
    serializer_class = CustomPasswordResetSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uid, token = serializer.send_reset_email()
        return Response({"uid": uid, "token": token})


class PasswordResetConfirmView(GenericAPIView):
    serializer_class = CustomChangePasswordSerializer

    def post(self, request, uidb64, token):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = get_object_or_404(User, pk=uid)
        if default_token_generator.check_token(user, token):
            serializer.change_password()
            return Response({"message": "Password has been reset successfully."}, status=status.HTTP_200_OK)
        else:
            return Response({"message": "Invalid password reset link."}, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(generics.GenericAPIView):
    serializer_class = CustomChangePasswordSerializer

    def put(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password has been reset."})


def searchView(request):
    if request.method == "POST":
        age = request.POST.get("age")
        university_name = request.POST.get("university_name")
        program = request.POST.get("program")
        username = request.POST.get("username")

        profiles = UserProfile.objects.filter(
            Q(age=age) | Q(age__isnull=True),
            Q(university_name=university_name) | Q(
                university_name__isnull=True),
            Q(program=program) | Q(program__isnull=True),
            Q(username__icontains=username) | Q(username__isnull=True),
        ).select_related("user")

        results = []
        for profile in profiles:
            user = profile.user
            results.append(
                {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "profile_picture": profile.profile_picture.url
                    if profile.profile_picture
                    else None,
                    "age": profile.age,
                    "university_name": profile.university_name,
                    "basic_information": profile.basic_information,
                    "passions": profile.passions,
                    "about_section": profile.about_section,
                }
            )

        return JsonResponse({"status": "success", "results": results})
    else:
        return JsonResponse({"status": "error"})


class UserProfileListCreateView(generics.ListCreateAPIView):
    queryset = UserProfile.objects.all()
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset()
        queryset = UserProfileSerializer.setup_eager_loading(queryset)
        return queryset


class UserProfileRetrieveUpdateView(generics.RetrieveUpdateAPIView):
    queryset = UserProfile.objects.all()
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = super().get_queryset()
        queryset = UserProfileSerializer.setup_eager_loading(queryset)
        return queryset


@login_required
class AccountDeleteView(generics.DestroyAPIView):
    def post(self, request):
        if request.method == "POST":
            password = request.POST.get("password")
            if request.user.check_password(password):
                # Password confirmation successful, proceed with deletion
                request.user.delete()
                return JsonResponse({"success": True})
            else:
                # Incorrect password, return an error response
                return JsonResponse({"success": False, "error": "Incorrect password."})
        else:
            return JsonResponse({"success": False, "error": "Invalid request method."})


class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return UserProfile.objects.filter(user=user)


class ProfileListView(generics.ListAPIView):
    serializer_class = ProfileViewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return UserProfileViewers.objects.filter(viewed_by=user)


class FavoriteListView(generics.ListCreateAPIView):
    serializer_class = FavoriteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return Favorite.objects.filter(user=user)


class FavoriteDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FavoriteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        return Favorite.objects.filter(user=user)


class MessageListView(LoginRequiredMixin, UpdateAPIView):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]

    def get(self, request):
        messages = Message.objects.filter(
            Q(sender=request.user) | Q(recipient=request.user)
        ).order_by("-timestamp")
        serializer = self.serializer_class(messages, many=True)
        return JsonResponse(serializer.data, safe=False)


@api_view(['POST'])
def update_user_coins(request):
    user = request.user
    coins_to_add = request.data.get('coins', 0)

    if coins_to_add <= 0:
        return Response({"error": "Invalid coin amount"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        profile = UserProfile.objects.get(user=user)
        profile.usercoins += coins_to_add
        profile.save()
        return Response({"usercoins": profile.usercoins}, status=status.HTTP_200_OK)
    except UserProfile.DoesNotExist:
        return Response({"error": "User profile not found"}, status=status.HTTP_404_NOT_FOUND)


# class CustomPasswordResetView(APIView):
#     def post(self, request, *args, **kwargs):
#         serializer = CustomPasswordResetSerializer(data=request.data)
#         if serializer.is_valid():
#             uid, token = serializer.send_reset_email()
#             reset_url = f"{request.build_absolute_uri(
#                 '/reset-password/')}?uid={uid}&token={token}"
#             send_mail(
#                 'Password Reset Request',
#                 f'Please use the following link to reset your password: {
#                     reset_url}',
#                 settings.EMAIL_HOST_USER,
#                 [serializer.validated_data['email']],
#                 fail_silently=False,
#             )
#             return Response({"message": "Password reset email sent."}, status=status.HTTP_200_OK)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# class CustomChangePasswordView(APIView):
#     permission_classes = [permissions.IsAuthenticated]

#     def post(self, request, *args, **kwargs):
#         serializer = CustomChangePasswordSerializer(
#             data=request.data, context={'request': request})
#         if serializer.is_valid():
#             serializer.change_password()
#             return Response({"message": "Password changed successfully."}, status=status.HTTP_200_OK)
#         return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
