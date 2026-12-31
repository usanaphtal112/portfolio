import re
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles.finders import FileSystemFinder
from django.templatetags.static import static


def resume_available():
    path = settings.BASE_DIR / "static" / settings.PUBLIC_RESUME
    try:
        with path.open("rb") as pdf:
            if not re.fullmatch(rb"%PDF-[12]\.\d", pdf.read(8)):
                return False
            size = pdf.seek(0, 2)
            pdf.seek(max(0, size - 1024))
            trailer = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*$", pdf.read())
            if not trailer or not 0 < int(trailer[1]) < size:
                return False
            # The final cross-reference can be a table or a compressed stream.
            pdf.seek(int(trailer[1]))
            return bool(re.match(rb"xref\b|\d+\s+\d+\s+obj\b", pdf.read(64)))
    except OSError:
        return False


def resume_url():
    return static(settings.PUBLIC_RESUME) if resume_available() else None


def site_context(request):
    return {
        "resume_url": resume_url(),
        "contact_email": settings.CONTACT_EMAIL,
    }


class PublicAssetFinder(FileSystemFinder):
    """Keep other documents out of runserver and collectstatic."""

    @staticmethod
    def public(path):
        name = Path(path).as_posix()
        if name == settings.PUBLIC_RESUME:
            return resume_available()
        if name.lower().startswith("documents/") or name.lower().endswith(".pdf"):
            return False
        # Archived client screenshots are not cleared for the public catalog.
        return name not in {
            "images/nurses-catalyst.png",
            "images/techsky-shop.jpg",
            "images/uruyange-platform.png",
        }

    def find_location(self, root, path, prefix=None):
        # runserver intercepts static URLs before Django can redirect them.
        if Path(path).as_posix() == "documents/resume.pdf":
            path = settings.PUBLIC_RESUME
        if self.public(path):
            return super().find_location(root, path, prefix)
        return None

    def list(self, ignore_patterns):
        for path, storage in super().list(ignore_patterns):
            if self.public(path):
                yield path, storage
