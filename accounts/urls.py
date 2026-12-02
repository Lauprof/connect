from django.urls import path
from django.contrib.auth.views import LogoutView

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("signup/", views.signup, name="signup"),
    path("login/", views.ConnectLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", views.profile_edit, name="profile"),
    path(
        "profile/photos/<int:photo_id>/delete/",
        views.delete_profile_photo,
        name="delete_profile_photo",
    ),
    path("discover/", views.discover, name="discover"),
    path("interact/<int:user_id>/<str:kind>/", views.interact, name="interact"),
    path("matches/", views.matches, name="matches"),
    path("matches/<int:match_id>/", views.conversation, name="conversation"),
]
