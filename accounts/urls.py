from django.urls import path
from .views import (
    UserProfileView,
    UserRegistrationView,
    LoginView,
    PasswordResetView,
    PasswordResetConfirmView,
    ChangePasswordView,
    UserProfileRetrieveUpdateView,
    ProfileListView,
    FavoriteListView,
    FavoriteDetailView,
    MessageListView,
    AccountDeleteView,
    searchView,
    VerifyEmailView,
    LogoutView
)

urlpatterns = [
    path('register/', UserRegistrationView.as_view(), name='register'),
    path('login/', LoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('verify/email/', VerifyEmailView.as_view(), name='verify_email'),
    path('update/profile/', UserProfileRetrieveUpdateView.as_view(), name='update_profile'),
    path('password/reset/', PasswordResetView.as_view(), name='password_reset'),
    path('password/reset/confirm/', PasswordResetConfirmView.as_view(), name='confirm_password_reset'),
    path('change/password/', ChangePasswordView.as_view(), name='change_password'),
    path('view/profile/', UserProfileView.as_view(), name='profile_view'),
    path('view/profile/list/', ProfileListView.as_view(), name='profile_view_list'),
    path('favorite/list/', FavoriteListView.as_view(), name='favorite_list'),
    path('favorite-detail/<int:pk>/', FavoriteDetailView.as_view(), name='favorite_detail'),
    path('message/list/', MessageListView.as_view(), name='message_list'),
    path('delete/', AccountDeleteView, name='delete_account'),
    path('search/', searchView, name='search'),
]
