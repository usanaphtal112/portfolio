(() => {
    const viewer = document.querySelector('#status-viewer');
    const launch = document.querySelector('.status-launch');
    if (!viewer?.showModal || !launch) return;

    const ring = launch.querySelector('.status-ring');
    const stage = viewer.querySelector('.story-stage');
    const progress = viewer.querySelector('.story-progress');
    const position = viewer.querySelector('#story-position');
    const play = viewer.querySelector('[data-play]');
    const prev = viewer.querySelector('[data-prev]');
    const next = viewer.querySelector('[data-next]');
    const storageKey = 'naphtal.seenStatuses';
    const seen = new Set();
    let stories = Array.from(stage.querySelectorAll('.story'));
    let index = 0;
    let animation;
    let paused;
    let press;
    let expiryTimer;

    try {
        const saved = JSON.parse(localStorage.getItem(storageKey));
        if (Array.isArray(saved)) {
            for (const story of stories) {
                if (saved.includes(story.dataset.key)) seen.add(story.dataset.key);
            }
        }
    } catch { /* Private browsing may disable storage. */ }

    function drawRing() {
        ring.replaceChildren();
        launch.disabled = !stories.length;
        if (!stories.length) return;
        const size = 100 / stories.length;
        const gap = Math.min(1.25, size / 4);
        let unread = 0;
        stories.forEach(({dataset}, i) => {
            const segment = document.createElementNS(ring.namespaceURI, 'circle');
            segment.setAttribute('cx', 100);
            segment.setAttribute('cy', 100);
            segment.setAttribute('r', 98);
            segment.setAttribute('pathLength', 100);
            if (stories.length > 1) {
                segment.setAttribute('stroke-dasharray', [size - gap, 100 - size + gap].join(' '));
                segment.setAttribute('stroke-dashoffset', -i * size - gap / 2);
            }
            if (seen.has(dataset.key)) segment.classList.add('read');
            else unread++;
            ring.append(segment);
        });
        launch.setAttribute('aria-label', 'View status, ' + unread + ' unseen of ' + stories.length);
    }

    function syncPlayback() {
        const stopped = paused || press || document.hidden;
        play.classList.toggle('paused', Boolean(stopped));
        play.setAttribute('aria-label', stopped ? 'Play status' : 'Pause status');
        if (stopped) animation.pause();
        else animation.play();
    }

    function show(target) {
        if (!stories.length || target >= stories.length) {
            viewer.close();
            return;
        }
        animation?.cancel();
        index = Math.max(target, 0);
        const current = stories[index];
        const image = current.querySelector('img');
        if (image && !image.src) {
            image.onerror = () => {
                image.remove();
                current.classList.add('text-story');
            };
            image.src = image.dataset.src;
        }
        progress.replaceChildren();
        stories.forEach((story, i) => {
            story.hidden = story !== current;
            const track = document.createElement('span');
            const bar = document.createElement('i');
            if (i < index) bar.style.transform = 'scaleX(1)';
            track.append(bar);
            progress.append(track);
        });
        stage.scrollTop = 0;
        position.textContent = current.dataset.kind + ' · ' + (index + 1) + ' of ' + stories.length;
        prev.disabled = index === 0;
        next.setAttribute('aria-label', index === stories.length - 1 ? 'Finish statuses' : 'Next status');
        const bar = progress.children[index].firstElementChild;
        const words = current.innerText.trim().split(/\s+/).length;
        animation = bar.animate(
            [{transform: 'scaleX(0)'}, {transform: 'scaleX(1)'}],
            {duration: Math.max(8500, words * 330), fill: 'forwards'}
        );
        animation.onfinish = () => show(index + 1);
        syncPlayback();

        seen.add(current.dataset.key);
        try {
            localStorage.setItem(storageKey, JSON.stringify([...seen]));
        } catch { /* Continue with in-memory progress. */ }
        drawRing();
    }

    // A tab may stay open past the 24-hour cutoff.
    function refresh() {
        clearTimeout(expiryTimer);
        const now = Date.now();
        const current = stories[index];
        let deadline = Infinity;
        stories = stories.filter(story => {
            if (!story.dataset.expires) return true;
            const end = Date.parse(story.dataset.expires);
            if (end <= now) {
                story.remove();
                return false;
            }
            deadline = Math.min(end, deadline);
            return true;
        });
        if (Number.isFinite(deadline)) expiryTimer = setTimeout(refresh, deadline - now);
        drawRing();
        if (viewer.open && stories.length !== progress.children.length) {
            const remaining = stories.indexOf(current);
            show(remaining < 0 ? Math.min(index, stories.length - 1) : remaining);
        }
    }

    launch.addEventListener('click', () => {
        refresh();
        if (!stories.length) return;
        paused = matchMedia('(prefers-reduced-motion: reduce)').matches;
        viewer.showModal();
        show(stories.findIndex(story => !seen.has(story.dataset.key)));
    });
    viewer.addEventListener('close', () => {
        animation?.cancel();
        press = null;
        launch.focus({preventScroll: true});
    });
    viewer.querySelector('[data-close]').addEventListener('click', () => viewer.close());
    viewer.addEventListener('click', event => {
        if (event.target === viewer) viewer.close();
    });
    prev.addEventListener('click', () => show(index - 1));
    next.addEventListener('click', () => show(index + 1));
    play.addEventListener('click', () => {
        paused = !paused;
        syncPlayback();
    });
    viewer.addEventListener('keydown', event => {
        if (event.key === 'ArrowLeft') show(index - 1);
        else if (event.key === 'ArrowRight') show(index + 1);
        else if (event.key === ' ' && !event.target.closest('a,button')) play.click();
        else return;
        event.preventDefault();
    });
    document.addEventListener('visibilitychange', () => {
        if (!document.hidden) refresh();
        if (viewer.open) syncPlayback();
    });

    stage.addEventListener('pointerdown', event => {
        if (!event.isPrimary || event.button !== 0 || event.target.closest('a')) return;
        stage.setPointerCapture(event.pointerId);
        press = event;
        syncPlayback();
    });
    stage.addEventListener('pointerup', event => {
        if (press?.pointerId !== event.pointerId) return;
        const dx = event.clientX - press.clientX;
        const dy = event.clientY - press.clientY;
        const duration = event.timeStamp - press.timeStamp;
        press = null;
        syncPlayback();
        if (Math.abs(dx) > Math.max(45, Math.abs(dy))) {
            show(index + (dx < 0 ? 1 : -1));
        } else if (duration < 300 && Math.hypot(dx, dy) < 12) {
            const bounds = stage.getBoundingClientRect();
            show(index + (event.clientX - bounds.left < bounds.width / 3 ? -1 : 1));
        }
    });
    stage.addEventListener('lostpointercapture', () => {
        if (press) {
            press = null;
            syncPlayback();
        }
    });
    refresh();
})();
