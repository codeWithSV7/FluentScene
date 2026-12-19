from django.contrib.auth.views import LogoutView
from django.urls import path
from studio import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.sign_in, name="login"),
    path("register/", views.register, name="register"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("api/me/", views.me),
    path("api/attempts/", views.practice),
    path("api/attempts/<int:pk>/", views.attempt),
    path("api/coach/", views.chat),
    path("api/words/", views.save_word),
    path("api/words/<int:pk>/", views.review),
    path("api/transcribe/", views.transcribe),
    path("api/history/", views.clear_history),
]
