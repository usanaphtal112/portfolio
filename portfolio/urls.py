from django.urls import path

from .statuses import status_editor, status_photo
from .views import (
    HomePageView,
    ProjectListView,
    ProjectDetailView,
    ResumeView,
    ContactMeView,
    AboutMeView,
    ProjectContactView,
)
from .chat import (
    handle_chat_message,
    reply_chat_view,
    handle_reply_message,
    check_reply_status,
    close_reply_session,
)

urlpatterns = [
    path("", HomePageView.as_view(), name="home_views"),
    path("status/editor/", status_editor, name="status_editor"),
    path("status/photo/<str:filename>/", status_photo, name="status_photo"),
    path("work/", ProjectListView.as_view(), name="project_work"),
    path("work/<slug:slug>/", ProjectDetailView.as_view(), name="project_detail"),
    path("resume/", ResumeView.as_view(), name="resume_view"),
    path("static/documents/resume.pdf", ResumeView.as_view(), name="legacy_resume"),
    path("aboutme/", AboutMeView.as_view(), name="aboutme"),
    path("contact/me/", ContactMeView.as_view(), name="contact_me_view"),
    path("project/contact/", ProjectContactView.as_view(), name="project_contact_me"),
    path("api/chat/", handle_chat_message, name="handle_chat_message"),
    path("chat/reply/<str:token>/", reply_chat_view, name="reply_chat"),
    path(
        "api/chat/reply/<str:token>/", handle_reply_message, name="handle_reply_message"
    ),
    path("api/chat/check-reply/", check_reply_status, name="check_reply_status"),
    path("api/chat/close/", close_reply_session, name="end_visitor_chat"),
    path(
        "api/chat/close/<str:token>/", close_reply_session, name="close_reply_session"
    ),
]
