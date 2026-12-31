import json
from pathlib import Path

from django.dispatch import receiver
from django.utils.autoreload import autoreload_started


CATALOG_PATH = Path(__file__).with_name("projects.json")
PROJECTS = sorted(json.loads(CATALOG_PATH.read_text("utf-8")), key=lambda p: p["order"])
BY_SLUG = {project["slug"]: project for project in PROJECTS}


@receiver(autoreload_started)
def watch_projects(sender, **kwargs):
    """Reload runserver when the project catalog changes."""
    sender.extra_files.add(CATALOG_PATH)


def work_context(query, archive):
    projects = (
        PROJECTS if archive else [p for p in PROJECTS if not p.get("archive_only")][:4]
    )
    return {
        "archive": archive,
        "is_list": query.get("layout") == "list",
        "projects": projects,
        "count": len(projects),
    }
