"use strict";

function setupWork(work) {
    const projects = document.getElementById("projects");
    const dialog = document.getElementById("case-dialog");
    const close = dialog.querySelector("button");
    const content = dialog.querySelector(".case-content");
    const entries = new Map(Array.from(projects.children, entry => [entry.id, entry]));
    const layouts = work.querySelectorAll("[data-layout]");
    const pageTitle = document.title;
    let opener;
    let returnY;

    function applyLayout() {
        const isList = new URLSearchParams(location.search).get("layout") === "list";
        projects.className = isList ? "list" : "showcase";
        for (const link of layouts) {
            if (link.dataset.layout === (isList ? "list" : "grid")) {
                link.setAttribute("aria-current", "true");
            } else {
                link.removeAttribute("aria-current");
            }
        }
    }

    function showCase(entry) {
        opener = entry.querySelector(".case-link");
        returnY = window.scrollY;
        dialog.querySelector(".kicker").textContent = entry.querySelector(".kicker").textContent;
        content.replaceChildren(entry.querySelector("template").content.cloneNode(true));
        const title = entry.querySelector("h2, h3").textContent;
        document.title = title + " — Naphtal Usabyuwera";
        dialog.showModal();
        dialog.scrollTop = 0;
        close.focus({ preventScroll: true });
    }

    work.addEventListener("click", event => {
        const link = event.target.closest("a");
        if (!link || event.button !== 0 || event.ctrlKey || event.metaKey ||
            event.shiftKey || event.altKey || event.defaultPrevented) return;

        if (link.matches("[data-layout]")) {
            event.preventDefault();
            if (link.hasAttribute("aria-current")) return;
            history.pushState(null, "", link.href);
            applyLayout();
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
            applyLayout();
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
}

const work = document.getElementById("work");
if (work) setupWork(work);

const backToWork = document.getElementById("back-to-work");
if (backToWork) {
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !event.target.closest("#chat2")) backToWork.click();
    });
}
