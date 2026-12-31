document.addEventListener('DOMContentLoaded', function () {
    const chatButton = document.querySelector('.chat-button');
    const chatPopup = document.getElementById('chat2');
    const sendButton = document.getElementById('sendButton');
    const chatInput = document.getElementById('chatInput');
    const chatMessages = document.getElementById('chatMessages');
    const charCountElement = document.getElementById('charCount');
    const charCounterElement = document.getElementById('charCounter');

    const sendIcon = sendButton.innerHTML;
    let isAwaitingResponse = false;
    let messageCount = 0;
    let currentReplyToken = null;
    let replyCheckInterval = null;

    // Initialize chat
    initializeChat();

    function initializeChat() {
        // Setup input handlers
        setupInputHandlers();
    }

    function setupInputHandlers() {
        // Auto-resize textarea
        chatInput.addEventListener('input', function() {
            // Reset height to auto to get the correct scrollHeight
            this.style.height = 'auto';

            // Set new height based on scrollHeight
            const newHeight = Math.min(this.scrollHeight, 120);
            this.style.height = newHeight + 'px';

            // Update character counter
            updateCharacterCounter();
        });

        // Handle mobile keyboard
        if (window.innerWidth <= 768) {
            chatInput.addEventListener('focus', function() {
                setTimeout(() => {
                    scrollToBottom();
                }, 300);
            });
        }
    }

    function updateCharacterCounter() {
        const currentLength = chatInput.value.length;
        const maxLength = 500;

        if (charCountElement && charCounterElement) {
            charCountElement.textContent = currentLength;

            if (currentLength > maxLength * 0.8) {
                charCounterElement.style.display = 'block';
                charCounterElement.style.color = currentLength > maxLength * 0.9 ? '#dc3545' : '#ffc107';
            } else {
                charCounterElement.style.display = 'none';
            }
        }
    }

    // Chat button toggle
    if (chatButton) {
        chatButton.addEventListener('click', toggleChat);
    }

    function toggleChat() {
        if (chatPopup.style.display === 'none' || chatPopup.style.display === '') {
            openChat();
        } else {
            closeChat();
        }
    }

    function openChat() {
        chatPopup.style.display = 'flex';
        chatButton.setAttribute('aria-expanded', 'true');
        document.body.classList.add('chat-overlay-active');
        if (currentReplyToken && !replyCheckInterval) startReplyChecking();

        // Focus input after animation
        setTimeout(() => {
            if (chatPopup.style.display === 'flex') chatInput.focus();
        }, 100);

        // Keep the conversation when the visitor reopens the chat.
        if (!chatMessages.childElementCount) {
            appendMessage("👋 Hi, I'm Naphtal. What would you like to know about my work?", 'bot');
        }

        // Handle mobile viewport
        if (window.innerWidth <= 768) {
            setTimeout(() => {
                scrollToBottom();
            }, 100);
        }
    }

    function closeChat() {
        chatPopup.style.display = 'none';
        chatButton.setAttribute('aria-expanded', 'false');
        document.body.classList.remove('chat-overlay-active');

        // Stop reply checking when chat is closed
        if (replyCheckInterval) {
            clearInterval(replyCheckInterval);
            replyCheckInterval = null;
        }

        if (chatPopup.contains(document.activeElement)) chatButton.focus({ preventScroll: true });
    }

    // Send message handlers
    sendButton.addEventListener('click', handleSendMessage);
    chatInput.addEventListener('keypress', function (e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            handleSendMessage();
        }
    });

    async function handleSendMessage() {
        if (isAwaitingResponse) return;

        const message = chatInput.value.trim();
        if (!message) return;

        // Add user message
        appendMessage(message, 'user');
        chatInput.value = '';
        chatInput.style.height = 'auto';
        updateCharacterCounter();
        messageCount++;

        // Set loading state
        setLoadingState(true);
        showTypingIndicator();

        try {
            // Send to backend
            const response = await fetch('/api/chat/', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCookie('csrftoken')
                },
                body: JSON.stringify({
                    message: message,
                    timestamp: new Date().toISOString()
                })
            });

            const data = await response.json();
            hideTypingIndicator();

            if (data.success) {
                // Add bot response
                appendMessage(data.bot_response, 'bot');

                // Store reply token if provided
                if (data.reply_token) {
                    currentReplyToken = data.reply_token;
                    if (chatPopup.style.display === 'flex') startReplyChecking();
                }

                // Add follow-up suggestions after first message
                if (messageCount === 1) {
                    setTimeout(() => {
                        appendMessage("💡Please wait a moment for a reply—don’t close this chat tab.", 'bot');
                    }, 1500);
                }
            } else {
                appendMessage("Your message couldn't be sent. Please try again or email me at " + chatPopup.dataset.email, 'bot');
            }
        } catch (error) {
            console.error('Chat error:', error);
            hideTypingIndicator();
            appendMessage("Connection issue. Please email me at " + chatPopup.dataset.email, 'bot');
        } finally {
            setLoadingState(false);
        }
    }

    function startReplyChecking() {
        // Don't start multiple intervals
        if (replyCheckInterval) {
            clearInterval(replyCheckInterval);
        }

        // Check for replies every 5 seconds
        replyCheckInterval = setInterval(async () => {
            if (!currentReplyToken) return;

            try {
                const response = await fetch('/api/chat/check-reply/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': getCookie('csrftoken')
                    },
                    body: JSON.stringify({
                        token: currentReplyToken
                    })
                });

                const data = await response.json();

                if (data.has_reply) {
                    appendMessage(data.reply, 'bot', false, false, "✨ <em>This was a direct reply from Naphtal!</em>");
                    // Stop checking for this token
                    currentReplyToken = null;
                    clearInterval(replyCheckInterval);
                    replyCheckInterval = null;
                }
            } catch (error) {
                console.error('Reply check error:', error);
            }
        }, 5000); // Check every 5 seconds

        // An old timeout must not stop polling for a newer message.
        const interval = replyCheckInterval;
        setTimeout(() => {
            if (replyCheckInterval === interval) {
                clearInterval(replyCheckInterval);
                replyCheckInterval = null;
            }
        }, 30 * 60 * 1000); // 30 minutes
    }

    function appendMessage(message, sender, isHtml = false, isSystem = false, replyNotice = null) {
        const messageContainer = document.createElement('div');
        messageContainer.className = isSystem ? 'system-message' : `message-container ${sender}`;

        const isUser = sender === 'user';
        const avatarSrc = isUser
            ? 'https://mdbcdn.b-cdn.net/img/Photos/new-templates/bootstrap-chat/ava4-bg.webp'
            : 'https://mdbcdn.b-cdn.net/img/Photos/new-templates/bootstrap-chat/ava3-bg.webp';

        const currentTime = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});

        // Format message (handle line breaks or HTML)
        const plainText = document.createElement('span');
        plainText.textContent = message;
        const formattedMessage = isHtml ? message : plainText.innerHTML.replace(/\n/g, '<br>');

        let noticeHtml = '';
        if (replyNotice) {
            noticeHtml = `<div class="reply-notice">${replyNotice}</div>`;
        }

        messageContainer.innerHTML = `
            ${!isUser ? `<img src="${avatarSrc}" alt="avatar" class="message-avatar">` : ''}
            <div class="message-content">
                <div class="message-bubble">
                    ${formattedMessage}
                </div>
                ${noticeHtml}
                <div class="message-time">${currentTime}</div>
            </div>
            ${isUser ? `<img src="${avatarSrc}" alt="avatar" class="message-avatar">` : ''}
        `;

        chatMessages.appendChild(messageContainer);
        scrollToBottom();

        // Add entrance animation
        setTimeout(() => {
            messageContainer.style.opacity = '1';
            messageContainer.style.transform = 'translateY(0)';
        }, 10);
    }

    function showTypingIndicator() {
        const typingContainer = document.createElement('div');
        typingContainer.className = 'message-container bot';
        typingContainer.id = 'typingIndicator';

        typingContainer.innerHTML = `
            <img src="https://mdbcdn.b-cdn.net/img/Photos/new-templates/bootstrap-chat/ava3-bg.webp"
                 alt="avatar" class="message-avatar">
            <div class="message-content">
                <div class="message-bubble typing-indicator">
                    <div class="typing-dots">
                        <span></span>
                        <span></span>
                        <span></span>
                    </div>
                    <span>Naphtal is typing...</span>
                </div>
            </div>
        `;

        chatMessages.appendChild(typingContainer);
        scrollToBottom();
    }

    function hideTypingIndicator() {
        const typingElement = document.getElementById('typingIndicator');
        if (typingElement) {
            typingElement.remove();
        }
    }

    function setLoadingState(loading) {
        isAwaitingResponse = loading;
        chatInput.disabled = loading;
        sendButton.disabled = loading;

        if (loading) {
            sendButton.innerHTML = `
                <div class="spinner-border spinner-border-sm" role="status" style="width: 16px; height: 16px;">
                    <span class="visually-hidden">Loading...</span>
                </div>
            `;
        } else {
            sendButton.innerHTML = sendIcon;
        }
    }

    function scrollToBottom() {
        setTimeout(() => {
            chatMessages.scrollTop = chatMessages.scrollHeight;
        }, 10);
    }

    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }

    // Handle window resize
    window.addEventListener('resize', function() {
        if (chatPopup.style.display === 'flex') {
            setTimeout(() => {
                scrollToBottom();
            }, 100);
        }
    });

    // Handle orientation change on mobile
    window.addEventListener('orientationchange', function() {
        setTimeout(() => {
            if (chatPopup.style.display === 'flex') {
                scrollToBottom();
            }
        }, 500);
    });

    // Close chat when clicking outside on mobile
    document.addEventListener('click', function(e) {
        if (window.innerWidth <= 768 && chatPopup.style.display === 'flex') {
            if (!chatPopup.contains(e.target) && !chatButton.contains(e.target)) {
                closeChat();
            }
        }
    });

    // Prevent body scroll when chat is open on mobile
    chatPopup.addEventListener('touchmove', function(e) {
        e.stopPropagation();
    });

    // Global function for closing chat from header button
    window.toggleChat = toggleChat;

    // Keyboard shortcuts
    document.addEventListener('keydown', function(e) {
        // Escape to close chat
        if (e.key === 'Escape' && chatPopup.style.display === 'flex') {
            closeChat();
        }
    });

    // Clean up intervals when page is unloaded
    window.addEventListener('beforeunload', function() {
        if (replyCheckInterval) {
            clearInterval(replyCheckInterval);
        }
    });

});
