import json
from pathlib import Path

from django.dispatch import receiver
from django.utils.autoreload import autoreload_started


ROLES = {
    "all": "All Work",
    "analytics": "Data Analytics",
    "data-engineering": "Data Engineering",
    "ml": "AI & Machine Learning",
    "backend": "Software Engineering",
    "ops": "DevOps & MLOps",
}
CATALOG_PATH = Path(__file__).with_name("projects.json")
PROJECTS = json.loads(CATALOG_PATH.read_text("utf-8"))
BY_SLUG = {project["slug"]: project for project in PROJECTS}


@receiver(autoreload_started)
def watch_projects(sender, **kwargs):
    """Reload runserver when the project catalog changes."""
    sender.extra_files.add(CATALOG_PATH)


def selection(role, archive):
    if role == "all":
        projects = sorted(PROJECTS, key=lambda p: p["order"])
    else:
        projects = sorted(
            (p for p in PROJECTS if role in p["roles"]),
            key=lambda p: p["roles"][role],
        )
    if not archive:
        projects = [p for p in projects if not p.get("archive_only")][:4]
    return [p["slug"] for p in projects]


def work_context(query, archive):
    """Share the same ordering and copy between Django and instant filtering."""
    role = query.get("role", "all")
    if role not in ROLES:
        role = "all"
    plans = {key: selection(key, archive) for key in ROLES}
    visible = plans[role]
    entries = []
    for slug in [*visible, *(key for key in BY_SLUG if key not in visible)]:
        project = BY_SLUG[slug]
        copy = project.get("emphasis", {}).get(role, {})
        entries.append({**project, **copy, "visible": slug in visible})

    variants = {
        p["slug"]: {
            "all": {"title": p["title"], "summary": p["summary"]},
            **p["emphasis"],
        }
        for p in PROJECTS
        if "emphasis" in p
    }
    return {
        "archive": archive,
        "filters": ROLES,
        "role": role,
        "is_list": query.get("layout") == "list",
        "projects": entries,
        "count": len(visible),
        "catalog": {"plans": plans, "variants": variants},
    }
