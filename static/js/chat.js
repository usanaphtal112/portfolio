(() => {
    const panel = document.querySelector('.chat-panel');
    if (!panel) return;

    const find = selector => panel.querySelector(selector);
    const owner = panel.dataset.participant === 'owner';
    const launcher = document.querySelector('.chat-button');
    const dialog = document.getElementById('chat2');
    const body = find('.chat-body');
    const log = find('#chatMessages');
    const welcome = find('.chat-welcome');
    const ended = find('.chat-ended');
    const form = find('.chat-composer');
    const input = find('#chatInput');
    const send = find('#sendButton');
    const endButton = find('.chat-end');
    const confirmation = find('.chat-confirm');
    const notice = find('.chat-notice');
    const clock = find('.chat-clock');
    let chatId = null;
    let last = 0;
    let deadline = 0;
    let idleHours;
    let restart = false;
    let ready = false;
    let busy = false;
    let poll;
    let countdown;
    let reading;
    let draftId;
    let pinned = true;

    function unread(value) {
        if (!launcher) return;
        launcher.classList.toggle('chat-unread', value);
        launcher.setAttribute('aria-label', value ? 'New reply from Naphtal' : 'Chat with Naphtal');
    }

    body.addEventListener('scroll', () => {
        pinned = body.scrollHeight - body.scrollTop - body.clientHeight < 90;
    });
    new ResizeObserver(() => {
        if (pinned && last) body.scrollTop = body.scrollHeight;
    }).observe(body);

    function announce(message, error = false) {
        notice.textContent = message;
        notice.classList.toggle('error', error);
    }

    function updateControls() {
        input.readOnly = busy;
        send.disabled = busy || !ready || !input.value.trim();
        endButton.disabled = busy;
        endButton.hidden = !chatId || !confirmation.hidden;
        form.hidden = !ended.hidden || !confirmation.hidden;
        if (welcome) welcome.hidden = !ready || Boolean(chatId) || !ended.hidden;
    }

    function resize() {
        input.style.height = 'auto';
        input.style.height = input.scrollHeight + 'px';
        updateControls();
    }

    function stopReading() {
        clearTimeout(poll);
        reading?.abort();
        reading = null;
    }

    function finish() {
        stopReading();
        clearInterval(countdown);
        chatId = null;
        unread(false);
        last = 0;
        deadline = 0;
        ready = false;
        log.replaceChildren();
        input.value = '';
        confirmation.hidden = true;
        ended.hidden = false;
        announce('');
        clock.textContent = 'Conversation ended';
        clock.classList.remove('urgent');
        updateControls();
    }

    function showTime() {
        const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
        const minutes = Math.ceil(seconds / 60);
        const hours = Math.floor(minutes / 60);
        const remainder = minutes % 60;
        const left = [hours && hours + 'h', remainder && remainder + 'm'].filter(Boolean).join(' ');
        clock.textContent = seconds ? 'Ends in ' + left + ' · Resets on send' : 'Checking session…';
        clock.classList.toggle('urgent', minutes <= 5);
        if (!seconds && document.hidden) {
            log.replaceChildren();
            last = 0;
        }
        if (!seconds && !reading && !busy && !document.hidden) refresh();
    }

    function addMessage(message) {
        if (message.id <= last) return;
        const line = document.createElement('div');
        const mine = message.sender === panel.dataset.participant;
        line.className = mine ? 'chat-line mine' : 'chat-line';
        const text = document.createElement('p');
        text.textContent = message.text;
        const time = document.createElement('time');
        const at = new Date(message.at * 1000);
        time.dateTime = at.toISOString();
        const name = mine ? 'You' : owner ? 'Visitor' : 'Naphtal';
        time.textContent = name + ' · ' + at.toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
        line.append(text, time);
        log.append(line);
        last = message.id;
    }

    function sync(data) {
        if (chatId && data.chat_id !== chatId) {
            finish();
            return;
        }
        ready = true;
        idleHours = data.idle_hours;
        chatId = data.chat_id;
        const scroll = !last || busy || pinned;
        if (chatId) {
            restart = false;
            if (visible()) {
                data.messages.forEach(addMessage);
            } else if (data.messages.some(message => message.sender === 'owner' && message.id > last)) {
                unread(true);
            }
            deadline = Date.now() + (data.expires - data.now) * 1000;
            clearInterval(countdown);
            countdown = setInterval(showTime, 10000);
            showTime();
        } else {
            clock.textContent = 'Ends after ' + idleHours + 'h of inactivity';
        }
        updateControls();
        if (scroll && chatId) body.scrollTop = body.scrollHeight;
    }

    async function request(url, payload, controller) {
        const options = {signal: controller.signal, cache: 'no-store'};
        if (payload) {
            const cookie = document.cookie.split('; ').find(item => item.startsWith('csrftoken='));
            options.method = 'POST';
            options.headers = {
                'Content-Type': 'application/json',
                'X-CSRFToken': cookie?.slice(10) || form.elements.csrfmiddlewaretoken.value,
            };
            options.body = JSON.stringify({...payload, chat_id: chatId});
        }
        const timeout = setTimeout(() => controller.abort(), 13000);
        try {
            const response = await fetch(url + '?after=' + last, options);
            if (response.status === 410) return null;
            if (response.status === 403) throw new Error('Refresh the page and try again.');
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Could not connect. Try again.');
            return data;
        } finally {
            clearTimeout(timeout);
        }
    }

    function visible() {
        return !document.hidden && (owner || dialog.open);
    }

    function schedule(delay = 3500) {
        clearTimeout(poll);
        if (document.hidden || busy || !ended.hidden) return;
        if (chatId || (visible() && !ready)) {
            poll = setTimeout(refresh, visible() ? delay : 15000);
        }
    }

    async function refresh() {
        if (document.hidden || (!visible() && !chatId) || busy || reading || !ended.hidden || restart) return;
        const controller = new AbortController();
        reading = controller;
        let delay = 3500;
        try {
            const data = await request(panel.dataset.check, null, controller);
            if (reading !== controller) return;
            if (!data) return finish();
            if (!notice.classList.contains('error')) announce('');
            sync(data);
            if (chatId && data.expires - data.now < (idleHours * 3600 - 300)) {
                delay = 10000;
            }
        } catch {
            if (reading !== controller) return;
            if (deadline && Date.now() >= deadline) return finish();
            announce('Connection interrupted. Reconnecting…');
            delay = 7000;
        } finally {
            if (reading === controller) {
                reading = null;
                schedule(delay);
            }
        }
    }

    async function submit(closing) {
        if (busy || !ready || (!closing && !input.value.trim())) return;
        stopReading();
        busy = true;
        updateControls();
        announce(closing ? 'Ending chat…' : 'Sending…');
        try {
            draftId ||= crypto.randomUUID?.() || Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-');
            const data = await request(closing ? panel.dataset.close : panel.dataset.send,
                closing ? {} : {message: input.value.trim(), request_id: draftId, restart},
                new AbortController());
            if (!data || data.closed) return finish();
            input.value = '';
            draftId = null;
            resize();
            announce('');
            sync(data);
        } catch (error) {
            announce(error.name === 'Error' ? error.message : 'Couldn’t confirm delivery. Try again.', true);
        } finally {
            busy = false;
            updateControls();
            if (visible() && !form.hidden) input.focus({preventScroll: true});
            schedule();
        }
    }

    function start() {
        ready = false;
        ended.hidden = true;
        confirmation.hidden = true;
        updateControls();
        if (restart) {
            ready = true;
            clock.textContent = 'New conversation';
            updateControls();
        } else refresh();
    }

    input.addEventListener('input', () => {
        draftId = null;
        resize();
    });
    input.addEventListener('keydown', event => {
        if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
            event.preventDefault();
            form.requestSubmit();
        }
    });
    form.addEventListener('submit', event => {
        event.preventDefault();
        submit(false);
    });
    find('.chat-restart')?.addEventListener('click', () => {
        restart = true;
        start();
        input.focus();
        resize();
    });
    panel.querySelectorAll('[data-prompt]').forEach(button => {
        button.addEventListener('click', () => {
            if (busy) return;
            input.value = button.dataset.prompt;
            draftId = null;
            resize();
            input.focus();
        });
    });
    endButton.addEventListener('click', () => {
        confirmation.hidden = false;
        updateControls();
        find('[data-cancel]').focus();
    });
    find('[data-cancel]').addEventListener('click', () => {
        confirmation.hidden = true;
        updateControls();
        input.focus();
    });
    find('[data-confirm]').addEventListener('click', () => submit(true));

    if (owner) {
        start();
    } else {
        launcher.addEventListener('click', () => {
            stopReading();
            unread(false);
            last = 0;
            launcher.setAttribute('aria-expanded', 'true');
            dialog.showModal();
            if (ended.hidden) start();
            else find('.chat-restart').focus();
        });
        find('.chat-dismiss').addEventListener('click', () => dialog.close());
        dialog.addEventListener('click', event => {
            if (event.target === dialog) dialog.close();
        });
        dialog.addEventListener('close', () => {
            stopReading();
            clearInterval(countdown);
            log.replaceChildren();
            if (chatId) schedule();
            launcher.setAttribute('aria-expanded', 'false');
            launcher.focus({preventScroll: true});
        });
    }
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) stopReading();
        else refresh();
    });
    window.addEventListener('pagehide', () => {
        stopReading();
        clearInterval(countdown);
        log.replaceChildren();
        last = 0;
    });
    window.addEventListener('pageshow', event => {
        if (event.persisted) refresh();
    });
})();
