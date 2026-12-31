from django.views.generic import TemplateView
from django.views import View
from django.core.mail import EmailMessage
from django.contrib import messages
from django.shortcuts import redirect, render
from django.http import Http404
from django.conf import settings
from .assets import resume_url
from .catalog import BY_SLUG, work_context
from .forms import ContactForm
from .statuses import profile_context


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
