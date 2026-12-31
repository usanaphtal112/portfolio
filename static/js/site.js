"use strict";

const menu = document.getElementById("navbarNav");
function closeMenu() {
    window.bootstrap?.Collapse.getInstance(menu)?.hide();
}
menu.addEventListener("click", event => {
    if (event.target.closest("a, button")) closeMenu();
});
document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.classList.contains("show")) {
        closeMenu();
        document.querySelector(".navbar-toggler").focus();
    }
});

const copyEmail = document.querySelector(".footer-email button");
if (copyEmail && navigator.clipboard?.writeText) {
    const email = copyEmail.previousElementSibling.textContent;
    const status = copyEmail.nextElementSibling;
    let reset;
    copyEmail.hidden = false;
    copyEmail.addEventListener("click", async () => {
        clearTimeout(reset);
        try {
            await navigator.clipboard.writeText(email);
            status.textContent = "Copied";
        } catch {
            status.textContent = "Select the address to copy it";
        }
        reset = setTimeout(() => { status.textContent = ""; }, 2500);
    });
}

// Keep the home intro brief and skip it for direct links and return visits.
const intro = document.getElementById("splashScreen");
if (intro && document.querySelector(".hero-section") && !location.hash &&
    !location.search && matchMedia("(prefers-reduced-motion: no-preference)").matches) {
    try {
        if (!sessionStorage.getItem("seenIntro")) {
            sessionStorage.setItem("seenIntro", "true");
            intro.classList.add("intro");
            intro.addEventListener("animationend", () => intro.remove(), { once: true });
        }
    } catch {
        // Storage can be disabled by the browser. Leave the main page visible.
    }
}
