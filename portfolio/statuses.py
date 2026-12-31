"""Profile updates live alongside the project catalog and ship with the site."""

import json
import logging
import os
import re
import secrets
from datetime import timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from uuid import uuid4

from django import forms
from django.conf import settings
from django.contrib import messages
from django.http import FileResponse, Http404
from django.http.request import split_domain_port
from django.middleware.csrf import rotate_token
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_safe, require_http_methods

from .catalog import BY_SLUG, PROJECTS

logger = logging.getLogger(__name__)
PHOTO_TYPES = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}


def is_local_editor(request):
    """The editor and its unlock page only exist on the development machine."""
    host, _ = split_domain_port(request.get_host())
    return (
        settings.DEBUG
        and not os.environ.get("VERCEL")
        and host in {"localhost", "127.0.0.1", "[::1]"}
        and request.META.get("REMOTE_ADDR") in {"127.0.0.1", "::1"}
        and not any(
            h in request.headers
            for h in ("Forwarded", "X-Forwarded-For", "X-Forwarded-Host")
        )
    )


def status_file():
    return settings.BASE_DIR / "portfolio" / "statuses.json"


def read_updates():
    try:
        updates = json.loads(status_file().read_text("utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(updates, list) or not all(
        isinstance(item, dict) and item.get("id") for item in updates
    ):
        raise ValueError("Invalid status collection")
    return updates


def write_updates(updates):
    path = status_file()
    data = json.dumps(updates, ensure_ascii=False, indent=2) + "\n"
    with NamedTemporaryFile(
        mode="w", dir=path.parent, encoding="utf-8", delete=False
    ) as temp:
        temp.write(data)
    Path(temp.name).replace(path)


def photo_path(name):
    if not re.fullmatch(r"[0-9a-f]{32}\.(jpg|png|webp)", name):
        raise Http404
    return status_file().parent / "status_media" / name


def expired(item, now):
    if not item.get("expires"):
        return False
    end = parse_datetime(item["expires"])
    return not end or timezone.is_naive(end) or end <= now


def describe(item, now):
    project = BY_SLUG.get(item.get("project"), {})
    image = project.get("artwork") or project.get("image")
    return {
        **item,
        "seen_key": item["id"] + ":" + item.get("updated", ""),
        "title": item.get("title") or project.get("title", ""),
        "text": item.get("text") or project.get("summary", ""),
        "kind": "Project" if project else "Personal",
        "url": reverse("project_detail", args=[project["slug"]])
        if project
        else reverse("aboutme"),
        "image": reverse("status_photo", args=[item["photo"]])
        if item.get("photo")
        else static(image)
        if image
        else "",
        "expired": expired(item, now),
        "ends_at": parse_datetime(item["expires"]) if item.get("expires") else None,
    }


def profile_context(request):
    now = timezone.now()
    try:
        updates = [
            describe(item, now)
            for item in read_updates()
            if not expired(item, now)
            and (not item.get("project") or item["project"] in BY_SLUG)
        ]
    except (OSError, ValueError, TypeError):
        logger.exception("Unable to read profile statuses")
        updates = []
    return {"updates": updates, "can_edit_status": is_local_editor(request)}


@never_cache
@require_safe
def status_photo(request, filename):
    path = photo_path(filename)
    now = timezone.now()
    if not any(
        item.get("photo") == filename and not expired(item, now)
        for item in read_updates()
    ):
        raise Http404
    try:
        return FileResponse(path.open("rb"), content_type=PHOTO_TYPES[path.suffix[1:]])
    except FileNotFoundError:
        raise Http404


class StatusForm(forms.Form):
    project = forms.ChoiceField(
        required=False,
        choices=[("", "Personal update")] + [(p["slug"], p["title"]) for p in PROJECTS],
    )
    title = forms.CharField(max_length=80, required=False)
    text = forms.CharField(
        max_length=300, required=False, widget=forms.Textarea(attrs={"rows": 4})
    )
    photo = forms.FileField(
        required=False,
        widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
    )
    clear_photo = forms.BooleanField(required=False)
    lifetime = forms.ChoiceField(
        choices=[("day", "24 hours"), ("keep", "Until I remove it")], initial="day"
    )

    def clean_photo(self):
        photo = self.cleaned_data.get("photo")
        if not photo:
            return None
        if photo.size > 3 * 1024 * 1024:
            raise forms.ValidationError("Choose a photo under 3 MB.")
        header = photo.read(12)
        photo.seek(0)
        if header.startswith(b"\xff\xd8\xff"):
            extension = "jpg"
        elif header.startswith(b"\x89PNG\r\n\x1a\n"):
            extension = "png"
        elif header[:4] == b"RIFF" and header[8:12] == b"WEBP":
            extension = "webp"
        else:
            raise forms.ValidationError("Use a JPEG, PNG or WebP image.")
        photo.name = f"{uuid4().hex}.{extension}"
        return photo

    def clean(self):
        data = super().clean()
        if not any(data.get(k) for k in ("project", "title", "text")):
            raise forms.ValidationError("Select a project or write a title or message.")
        return data

    def record(self, previous):
        data = self.cleaned_data
        now = timezone.now()
        item = {
            "id": previous.get("id") or uuid4().hex,
            "updated": now.isoformat(),
            "project": data["project"],
            "title": data["title"],
            "text": data["text"],
        }
        if data["lifetime"] == "day":
            item["expires"] = (now + timedelta(days=1)).isoformat()
        photo = data["photo"]
        if photo:
            path = photo_path(photo.name)
            path.parent.mkdir(exist_ok=True)
            with path.open("xb") as output:
                for chunk in photo.chunks():
                    output.write(chunk)
            item["photo"] = photo.name
        elif previous.get("photo") and not data["clear_photo"]:
            item["photo"] = previous["photo"]
        return item


def owner_key():
    """Create a random, local-only key once. Never put it in HTML or a URL."""
    path = settings.BASE_DIR / ".status-editor-key"
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        return path.read_text("utf-8").strip()
    key = secrets.token_urlsafe(24)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write(key)
    return key


@never_cache
@sensitive_post_parameters("owner_key")
@require_http_methods(["GET", "POST"])
def status_editor(request):
    if not is_local_editor(request):
        raise Http404

    secret = owner_key()
    if not secret:
        raise Http404
    fingerprint = salted_hmac("portfolio.status_editor", secret).hexdigest()
    action = request.POST.get("action")
    if action == "lock":
        request.session.pop("status_owner", None)
        request.session.cycle_key()
        rotate_token(request)
        return redirect("status_editor")
    if action == "unlock" and constant_time_compare(
        request.POST.get("owner_key", "").strip(), secret
    ):
        request.session.cycle_key()
        request.session["status_owner"] = fingerprint
        rotate_token(request)
        return redirect("status_editor")
    if not constant_time_compare(request.session.get("status_owner", ""), fingerprint):
        return render(
            request,
            "pages/status_editor.html",
            {"locked": True},
            status=403 if request.method == "POST" else 200,
        )
    return manage_statuses(request)


def manage_statuses(request):
    updates = read_updates()
    key = request.GET.get("edit")
    current = next((item for item in updates if item["id"] == key), {})
    if key and not current:
        raise Http404
    initial = {k: current.get(k, "") for k in ("project", "title", "text")}
    if current and not current.get("expires"):
        initial["lifetime"] = "keep"
    form = StatusForm(
        request.POST if request.method == "POST" else None,
        request.FILES or None,
        initial=initial,
    )
    if request.method == "POST":
        deleting = request.POST.get("action") == "delete"
        if deleting and not current:
            raise Http404
        if deleting or form.is_valid():
            remaining = [item for item in updates if item["id"] != key]
            if not deleting:
                remaining.insert(0, form.record(current))
            write_updates(remaining)
            old_photo = current.get("photo")
            if old_photo and not any(
                item.get("photo") == old_photo for item in remaining
            ):
                photo_path(old_photo).unlink(missing_ok=True)
            messages.success(
                request,
                "Status removed locally." if deleting else "Status saved locally.",
            )
            return redirect("status_editor")
    now = timezone.now()
    return render(
        request,
        "pages/status_editor.html",
        {
            "form": form,
            "current": current,
            "updates": [describe(item, now) for item in updates],
        },
    )
