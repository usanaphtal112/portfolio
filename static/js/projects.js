"use strict";

function setupWork(work) {
    const { plans, variants } = JSON.parse(document.getElementById("catalog").textContent);
    const projects = document.getElementById("projects");
    const controls = work.querySelectorAll("[data-role], [data-layout]");
    const category = document.getElementById("project-filter");
    const roleLinks = new Map(Array.from(work.querySelectorAll("[data-role]"), link => [link.dataset.role, link]));
    category.addEventListener("change", () => roleLinks.get(category.value).click());
    work.classList.add("enhanced");
    const dialog = document.getElementById("case-dialog");
    const close = dialog.querySelector("button");
    const content = dialog.querySelector(".case-content");
    const entries = new Map(Array.from(projects.children, entry => [entry.id, entry]));
    const pageURL = new URL(location.href);
    const pageTitle = document.title;
    let opener;
    let returnY;

    function applyFilters() {
        const params = new URLSearchParams(location.search);
        const value = params.get("role");
        const role = Object.hasOwn(plans, value) ? value : "all";
        const layout = params.get("layout") === "list" ? "list" : "grid";
        const slugs = plans[role];
        category.value = role;

        for (const control of controls) {
            const current = control.dataset.role === role || control.dataset.layout === layout;
            if (current) control.setAttribute("aria-current", "true");
            else control.removeAttribute("aria-current");
            const target = new URL(pageURL);
            target.searchParams.set("role", control.dataset.role || role);
            if ((control.dataset.layout || layout) === "list") target.searchParams.set("layout", "list");
            else target.searchParams.delete("layout");
            target.hash = "work";
            control.href = target;
        }

        for (const [slug, entry] of entries) {
            entry.hidden = !slugs.includes(slug);
            if (variants[slug]) {
                const copy = variants[slug][role] || variants[slug].all;
                entry.querySelector("h2, h3").textContent = copy.title;
                entry.querySelector(".summary").textContent = copy.summary;
                entry.querySelector(".case-link .visually-hidden").textContent = " for " + copy.title;
            }
        }
        projects.prepend(...slugs.map(slug => entries.get(slug)));
        projects.className = layout === "list" ? "list" : "showcase";
        document.getElementById("count").textContent =
            slugs.length + (slugs.length === 1 ? " project" : " projects");
    }

    function showCase(entry) {
        opener = entry.querySelector(".case-link");
        returnY = window.scrollY;
        dialog.querySelector(".kicker").textContent = entry.querySelector(".kicker").textContent;
        content.replaceChildren(entry.querySelector("template").content.cloneNode(true));
        const title = entry.querySelector("h2, h3").textContent;
        content.querySelector("h2").textContent = title;
        content.querySelector(".case-intro").textContent = entry.querySelector(".summary").textContent;
        document.title = title + " — Naphtal Usabyuwera";
        dialog.showModal();
        dialog.scrollTop = 0;
        close.focus({ preventScroll: true });
    }

    work.addEventListener("click", event => {
        const link = event.target.closest("a");
        if (!link || event.button !== 0 || event.ctrlKey || event.metaKey ||
            event.shiftKey || event.altKey || event.defaultPrevented) return;

        if (link.matches("[data-role], [data-layout]")) {
            event.preventDefault();
            if (link.hasAttribute("aria-current")) return;
            history.pushState(null, "", link.href);
            applyFilters();
        } else if (link.matches(".case-link") && dialog.showModal) {
            event.preventDefault();
            const entry = link.closest(".project");
            history.pushState({ project: entry.id }, "", link.href);
            showCase(entry);
        }
    });

    // A modal is one history entry. A direct visit to its URL gets the
    // server-rendered case page and needs no previous history entry.
    window.addEventListener("popstate", event => {
        if (event.state?.project && entries.has(event.state.project)) {
            showCase(entries.get(event.state.project));
        } else if (dialog.open) {
            dialog.close();
            content.replaceChildren();
            document.title = pageTitle;
            // The browser may scroll to #work and clear focus after popstate.
            requestAnimationFrame(() => {
                if (dialog.open || !opener.isConnected) return;
                window.scrollTo({ top: returnY, behavior: "instant" });
                opener.focus({ preventScroll: true });
            });
        } else {
            applyFilters();
        }
    });
    close.addEventListener("click", () => history.back());
    dialog.addEventListener("cancel", event => {
        event.preventDefault();
        history.back();
    });
    dialog.addEventListener("click", event => {
        if (event.target !== dialog) return;
        const bounds = dialog.getBoundingClientRect();
        if (event.clientX < bounds.left || event.clientX > bounds.right ||
            event.clientY < bounds.top || event.clientY > bounds.bottom) history.back();
    });
    applyFilters();
}

const work = document.getElementById("work");
if (work) setupWork(work);

const backToWork = document.getElementById("back-to-work");
if (backToWork) {
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !event.target.closest("#chat2")) backToWork.click();
    });
}
