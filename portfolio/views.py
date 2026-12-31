from django.views.generic import TemplateView
from django.views import View
from django.core.mail import EmailMessage
from django.contrib import messages
from django.shortcuts import redirect, render
import requests
from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
import uuid
import json
from datetime import datetime, timedelta
from .assets import resume_url
from .catalog import BY_SLUG, work_context
from .forms import ContactForm
from .statuses import profile_context

ACTIVE_REPLY_SESSIONS = {}


class HomePageView(TemplateView):
    template_name = "components/home.html"
    archive = False

    def get_context_data(self, **kwargs):
        context = work_context(self.request.GET, self.archive)
        if not self.archive:
            context.update(profile_context(self.request))
        return context


class ProjectListView(HomePageView):
    template_name = "pages/project.html"
    archive = True


class ProjectDetailView(TemplateView):
    template_name = "pages/case.html"

    def get_context_data(self, slug, **kwargs):
        if slug not in BY_SLUG:
            raise Http404
        return {"project": BY_SLUG[slug]}


class ResumeView(View):
    def get(self, request):
        url = resume_url()
        if not url:
            raise Http404
        return redirect(url)


class AboutMeView(TemplateView):
    template_name = "pages/aboutme.html"


class ContactMeView(View):
    template_name = "pages/contactme.html"
    success_url = "contact_me_view"

    def get(self, request):
        form = ContactForm()
        return render(request, self.template_name, {"form": form})

    def post(self, request):
        form = ContactForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data["name"]
            email = form.cleaned_data["email"]
            project = form.cleaned_data.get("project")
            subject = f"Portfolio inquiry from {name}"
            body = (
                f"Name: {name}\nEmail: {email}\nMessage: {form.cleaned_data['message']}"
            )
            if project:
                subject = f"Project inquiry - {project}"
                body = f"Project: {project}\n{body}"

            # Send from the configured mailbox, with the visitor as the reply target.
            message = EmailMessage(
                subject=subject,
                body=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[settings.CONTACT_EMAIL],
                reply_to=[email],
            )
            try:
                sent = message.send()
            except (OSError, ValueError):
                sent = False

            if sent:
                messages.success(request, "Your message has been sent successfully!")
                return redirect(self.success_url)
            messages.error(
                request,
                f"Your message could not be sent. Please try again or email {settings.CONTACT_EMAIL}.",
            )
        else:
            messages.error(
                request, "There was an error with your submission. Please try again."
            )
        return render(request, self.template_name, {"form": form})


class ProjectContactView(ContactMeView):
    template_name = "pages/project_contact.html"
    success_url = "project_work"

    def get(self, request):
        project = BY_SLUG.get(request.GET.get("project"))
        form = ContactForm(initial={"project": project["title"] if project else ""})
        return render(request, self.template_name, {"form": form})


def generate_reply_token():
    """Generate a unique reply token"""
    return str(uuid.uuid4())


def create_reply_session(original_message, user_info):
    """Create a temporary reply session"""
    token = generate_reply_token()
    session_data = {
        "original_message": original_message,
        "user_info": user_info,
        "created_at": datetime.now(),
        "messages": [],  # Store conversation history
        "active": True,
    }
    ACTIVE_REPLY_SESSIONS[token] = session_data
    return token


def cleanup_expired_sessions():
    """Clean up expired sessions (older than 24 hours)"""
    current_time = datetime.now()
    expired_tokens = []

    for token, session in ACTIVE_REPLY_SESSIONS.items():
        if current_time - session["created_at"] > timedelta(hours=24):
            expired_tokens.append(token)

    for token in expired_tokens:
        del ACTIVE_REPLY_SESSIONS[token]


def send_telegram_message(message, user_info=None, reply_token=None):
    """Send message to your Telegram with reply link"""
    bot_token = settings.TELEGRAM_BOT_TOKEN
    chat_id = settings.TELEGRAM_CHAT_ID

    # Create reply URL if token is provided
    reply_url = ""
    if reply_token:
        base_url = getattr(settings, "BASE_URL", "http://localhost:8000")
        reply_url = f"{base_url}/chat/reply/{reply_token}/"

    # Format the message nicely
    formatted_message = f"""
🔥 NEW MESSAGE FROM PORTFOLIO CHAT!

💬 Message: {message}
🕐 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🌐 IP: {user_info.get('ip', 'Unknown') if user_info else 'Unknown'}
📱 User Agent: {user_info.get('user_agent', 'Unknown') if user_info else 'Unknown'}

---
{f'🔗 Reply Link: {reply_url}' if reply_url else 'Reply directly to this chat to respond!'}
⏰ Link expires in 24 hours
    """

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    data = {"chat_id": chat_id, "text": formatted_message}

    try:
        response = requests.post(url, data=data, timeout=10)
        return response.json()
    except Exception as e:
        return None


@csrf_exempt
@require_http_methods(["POST"])
def handle_chat_message(request):
    """Handle incoming chat messages"""
    try:
        data = json.loads(request.body)
        message = data.get("message", "").strip()

        if not message:
            return JsonResponse({"error": "Message is required"}, status=400)

        # Clean up expired sessions
        cleanup_expired_sessions()

        # Get user info for better tracking
        user_info = {
            "ip": get_client_ip(request),
            "user_agent": request.META.get("HTTP_USER_AGENT", "Unknown"),
        }

        # Create reply session
        reply_token = create_reply_session(message, user_info)

        # Send to Telegram with reply link
        telegram_response = send_telegram_message(message, user_info, reply_token)

        if not telegram_response or not telegram_response.get("ok"):
            ACTIVE_REPLY_SESSIONS.pop(reply_token, None)
            return JsonResponse({"error": "Message delivery failed"}, status=503)

        return JsonResponse(
            {
                "success": True,
                "bot_response": f"Thanks for your message! I'll get back to you soon. You can also reach me directly at {settings.CONTACT_EMAIL}",
                "reply_token": reply_token,
            }
        )

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


def reply_chat_view(request, token):
    """Handle reply chat interface"""
    cleanup_expired_sessions()

    # Check if token exists and is valid
    if token not in ACTIVE_REPLY_SESSIONS:
        return render(request, "chats/reply_expired.html")

    session_data = ACTIVE_REPLY_SESSIONS[token]

    # Check if session is still active
    if not session_data.get("active", False):
        return render(request, "chats/reply_expired.html")

    context = {
        "token": token,
        "original_message": session_data["original_message"],
        "user_info": session_data["user_info"],
        "messages": session_data["messages"],
        "created_at": session_data["created_at"],
    }

    return render(request, "chats/reply_chat.html", context)


@csrf_exempt
@require_http_methods(["POST"])
def handle_reply_message(request, token):
    """Handle reply messages from you"""
    try:
        cleanup_expired_sessions()

        # Check if token exists and is valid
        if token not in ACTIVE_REPLY_SESSIONS:
            return JsonResponse({"error": "Session expired or invalid"}, status=400)

        session_data = ACTIVE_REPLY_SESSIONS[token]

        if not session_data.get("active", False):
            return JsonResponse({"error": "Session expired"}, status=400)

        data = json.loads(request.body)
        reply_message = data.get("message", "").strip()

        if not reply_message:
            return JsonResponse({"error": "Message is required"}, status=400)

        # Add your reply to the conversation
        message_data = {
            "sender": "admin",
            "message": reply_message,
            "timestamp": datetime.now().isoformat(),
        }
        session_data["messages"].append(message_data)

        # Store the reply in the shared session dict for user polling
        session_data["pending_reply"] = {
            "reply": reply_message,
            "timestamp": datetime.now().isoformat(),
        }

        return JsonResponse({"success": True, "message": "Reply sent successfully!"})

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def check_reply_status(request):
    """Check if there's a reply for the user"""
    try:
        data = json.loads(request.body)
        token = data.get("token")

        if not token:
            return JsonResponse({"has_reply": False})

        # Check if there's a pending reply in the shared session dict
        if token in ACTIVE_REPLY_SESSIONS:
            session_data = ACTIVE_REPLY_SESSIONS[token]
            pending_reply = session_data.get("pending_reply")
            if pending_reply:
                # Remove after delivering
                reply_text = pending_reply["reply"]
                del session_data["pending_reply"]
                return JsonResponse(
                    {
                        "has_reply": True,
                        "reply": pending_reply["reply"],
                        "timestamp": pending_reply["timestamp"],
                    }
                )

        return JsonResponse({"has_reply": False})

    except Exception as e:
        return JsonResponse({"has_reply": False})


def close_reply_session(request, token):
    """Close a reply session"""
    if token in ACTIVE_REPLY_SESSIONS:
        ACTIVE_REPLY_SESSIONS[token]["active"] = False

    return JsonResponse({"success": True, "message": "Session closed"})


def get_client_ip(request):
    """Get the real IP address of the client"""
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        ip = x_forwarded_for.split(",")[0]
    else:
        ip = request.META.get("REMOTE_ADDR")
    return ip


# def send_email_notification(message, user_info, reply_token=None):
#     """Send email notification as backup"""
#     from django.core.mail import send_mail
#     from django.conf import settings

#     reply_url = ""
#     if reply_token:
#         base_url = getattr(settings, "BASE_URL", "http://localhost:8000")
#         reply_url = f"{base_url}/chat/reply/{reply_token}/"

#     subject = "New Portfolio Chat Message"
#     email_message = f"""
#     New message from your portfolio:

#     Message: {message}
#     Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
#     IP: {user_info.get('ip', 'Unknown')}
#     User Agent: {user_info.get('user_agent', 'Unknown')}

#     {f'Reply Link: {reply_url}' if reply_url else ''}
#     """

#     try:
#         send_mail(
#             subject,
#             email_message,
#             settings.DEFAULT_FROM_EMAIL,
#             [settings.DEFAULT_FROM_EMAIL],  # Send to yourself
#             fail_silently=True,
#         )
#     except Exception as e:
#         pass
