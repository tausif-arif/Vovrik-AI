class SmartAgentWidget extends HTMLElement {
    constructor() {
        super();
        this.attachShadow({ mode: 'open' });
        this.isOpen = false;
        this.activeTab = 'home'; // 'home', 'chat', 'explore'
        this.messages = [];
        this.sessionToken = null;
        this.homeBlocks = [];
        this.config = null;
        this.hasUnread = false;
        this.tenantKey = this.getAttribute('data-tenant') || 'wk_test';
        this.apiBase = this.getAttribute('data-api') || 'http://localhost:8000';
        this.safeAreaInsets = { top: 0, right: 0, bottom: 0, left: 0 };
    }

    async connectedCallback() {
        await this.updateSafeAreaInsets();
        this.render();
        this.setupEventListeners();
        await this.initSession();
    }

    async updateSafeAreaInsets() {
        if ('environment' in window && window.environment) {
            // iOS Safari
            const insets = window.environment.safeAreaInsets;
            if (insets) {
                this.safeAreaInsets = {
                    top: parseInt(insets.top || '0'),
                    right: parseInt(insets.right || '0'),
                    bottom: parseInt(insets.bottom || '0'),
                    left: parseInt(insets.left || '0')
                };
            }
        } else if (window.visualViewport) {
            // Standard approach
            const vp = window.visualViewport;
            this.safeAreaInsets = {
                top: vp.offsetTop,
                right: Math.max(0, window.innerWidth - vp.width - vp.offsetLeft),
                bottom: Math.max(0, window.innerHeight - vp.height - vp.offsetTop),
                left: vp.offsetLeft
            };
        }
    }

    async initSession() {
        try {
            const res = await fetch(`${this.apiBase}/v1/widget/session`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Widget-Public-Key': this.tenantKey
                },
                body: JSON.stringify({ visitor: { referrer: window.location.href } })
            });
            if (res.ok) {
                const data = await res.json();
                this.sessionToken = data.session_token;
                this.config = data.widget;

                // Fetch home blocks
                await this.fetchHomeBlocks();

                // Fetch teaser
                const teaserRes = await fetch(`${this.apiBase}/v1/teaser`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Widget-Public-Key': this.tenantKey,
                        'Authorization': `Bearer ${this.sessionToken}`
                    },
                    body: JSON.stringify({ page_url: window.location.href, page_title: document.title })
                });

                if (teaserRes.ok) {
                    const teaserData = await teaserRes.json();
                    this.addMessage({ role: 'assistant', content: teaserData.text });
                    this.hasUnread = true;
                    this.updateTabBar();
                }
            } else {
                console.error("Failed to initialize session");
            }
        } catch (e) {
            console.error("Widget session error:", e);
        }
    }

    async fetchHomeBlocks() {
        const cached = localStorage.getItem(`sa_home_${this.tenantKey}`);
        if (cached) {
            try {
                const cachedData = JSON.parse(cached);
                // Check if cache is fresh (less than 5 minutes old)
                if (cachedData.timestamp && (Date.now() - cachedData.timestamp) < 300000) {
                    this.homeBlocks = cachedData.blocks || [];
                    this.renderHomeBlocks();
                    return;
                }
            } catch (e) { }
        }

        try {
            const url = new URL(`${this.apiBase}/v1/widget/home`);
            url.searchParams.append('page_url', window.location.href);

            const res = await fetch(url.toString(), {
                headers: {
                    'X-Widget-Public-Key': this.tenantKey,
                    'Authorization': `Bearer ${this.sessionToken}`
                }
            });
            if (res.ok) {
                const data = await res.json();
                this.homeBlocks = data.blocks || [];
                localStorage.setItem(`sa_home_${this.tenantKey}`, JSON.stringify({
                    blocks: this.homeBlocks,
                    timestamp: Date.now()
                }));
                this.renderHomeBlocks();
            }
        } catch (e) {
            console.error("Failed fetching home blocks", e);
            // Render cached blocks even if stale
            if (cached) {
                try {
                    const cachedData = JSON.parse(cached);
                    this.homeBlocks = cachedData.blocks || [];
                    this.renderHomeBlocks();
                } catch (e) {
                    console.error("Failed to parse cached blocks", e);
                }
            }
        }
    }

    render() {
        // Apply brand colors from config
        this.applyBrandColors();

        this.shadowRoot.innerHTML = `
            <style>
                :host {
                    --primary: #0070f3; /* default, will be overridden by config */
                    --primary-fade: linear-gradient(180deg, var(--primary) 0%, #ffffff 100%);
                    --bg: #fafafa;
                    --text: #171717;
                    --muted: #6b7280;
                    --border: #e5e7eb;
                    --radius: 16px;
                    --shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.1);
                    font-family: var(--font-geist-sans), -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                }

                :host([data-theme="dark"]) {
                    --bg: #171717;
                    --text: #fafafa;
                    --muted: #a1a1a1;
                    --border: #1f2937;
                }

                @media (prefers-reduced-motion: reduce) {
                    * {
                        transition: none !important;
                        animation: none !important;
                    }
                }

                .widget-container {
                    position: fixed;
                    bottom: calc(env(safe-area-inset-bottom) + 12px);
                    right: calc(env(safe-area-inset-right) + 12px);
                    z-index: 999999;
                    display: flex;
                    flex-direction: column;
                    align-items: flex-end;
                    width: 380px;
                    max-width: calc(100vw - 24px);
                }

                .launcher {
                    width: 56px;
                    height: 56px;
                    border-radius: 50%;
                    background: var(--primary);
                    color: white;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    cursor: pointer;
                    box-shadow: var(--shadow);
                    transition: transform 0.15s ease;
                    border: none;
                    margin-bottom: 12px;
                }

                .launcher:hover {
                    transform: scale(1.04);
                }

                .launcher:active {
                    transform: scale(0.96);
                }

                .launcher svg {
                    width: 24px;
                    height: 24px;
                    fill: currentColor;
                }

                .panel {
                    display: none;
                    width: 100%;
                    height: 100%;
                    max-height: calc(100vh - env(safe-area-inset-top) - env(safe-area-inset-bottom) - 24px);
                    background: white;
                    border-radius: var(--radius);
                    box-shadow: var(--shadow);
                    overflow: hidden;
                    border: 1px solid var(--border);
                    background: var(--bg);
                    flex-direction: column;
                }

                .panel.open {
                    display: flex;
                }

                /* Header Area */
                .header {
                    flex-shrink: 0;
                    background: var(--primary);
                    color: white;
                    padding: 16px;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    border-top-left-radius: calc(var(--radius) - 1px);
                    border-top-right-radius: calc(var(--radius) - 1px);
                    position: relative;
                    z-index: 10;
                }

                .header[dir="rtl"] {
                    flex-direction: row-reverse;
                }

                .header-title {
                    font-weight: 600;
                    font-size: 16px;
                    line-height: 1.4;
                }

                .header-subtitle {
                    font-size: 12px;
                    opacity: 0.9;
                    line-height: 1.4;
                }

                .close-btn {
                    background: transparent;
                    border: none;
                    color: white;
                    cursor: pointer;
                    font-size: 24px;
                    padding: 4px 8px;
                    border-radius: 50%;
                    transition: background-color 0.15s ease;
                }

                .close-btn:hover {
                    background-color: rgba(255, 255, 255, 0.2);
                }

                .close-btn:active {
                    background-color: rgba(255, 255, 255, 0.3);
                }

                /* Tab Bar */
                .tab-bar {
                    display: flex;
                    border-top: 1px solid var(--border);
                    background: var(--bg);
                    position: relative;
                    z-index: 5;
                    flex-shrink: 0;
                }

                .tab-btn {
                    flex: 1;
                    padding: 12px 0;
                    background: transparent;
                    border: none;
                    border-top: 2px solid transparent;
                    font-size: 14px;
                    font-weight: 500;
                    color: var(--muted);
                    cursor: pointer;
                    position: relative;
                    transition: all 0.15s ease;
                }

                .tab-btn:hover {
                    color: var(--text);
                    background-color: rgba(0, 0, 0, 0.02);
                }

                .tab-btn.active {
                    color: var(--primary);
                    border-top-color: var(--primary);
                }

                .unread-badge {
                    display: none;
                    position: absolute;
                    top: 8px;
                    right: 50%;
                    transform: translateX(50%);
                    width: 8px;
                    height: 8px;
                    background: #ef4444;
                    border-radius: 50%;
                    transition: opacity 0.15s ease;
                }

                .unread-badge.show {
                    display: block;
                }

                /* Views */
                .view {
                    display: none;
                    flex: 1;
                    overflow-y: auto;
                    background: var(--bg);
                    flex-direction: column;
                    width: 100%;
                    padding: 0;
                    margin: 0;
                }

                .view.active {
                    display: flex;
                }

                /* Home View */
                .home-view {
                    position: relative;
                    background: var(--bg);
                    flex: 1;
                    overflow: hidden;
                }

                .home-gradient {
                    position: absolute;
                    top: 0;
                    left: 0;
                    right: 0;
                    height: 120px;
                    background: var(--primary-fade);
                    opacity: 0.08;
                    z-index: 0;
                    pointer-events: none;
                }

                .blocks-container {
                    flex: 1;
                    overflow-y: auto;
                    padding: 16px;
                    z-index: 1;
                    position: relative;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    margin-top: 120px; /* Space for gradient */
                }

                /* Blocks */
                .block {
                    background: white;
                    border-radius: 12px;
                    box-shadow: 0 1px 3px rgb(0 0 0 / 0.05), 0 1px 2px rgb(0 0 0 / 0.1);
                    padding: 16px;
                    border: 1px solid var(--border);
                    transition: all 0.15s ease;
                    position: relative;
                    overflow: hidden;
                }

                .block:hover {
                    transform: translateY(-1px);
                    box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.08);
                    border-color: var(--primary);
                }

                .block:active {
                    transform: translateY(0);
                }

                .block-hero {
                    display: flex;
                    align-items: center;
                    gap: 16px;
                    background: transparent;
                    box-shadow: none;
                    border: none;
                    padding: 0;
                }

                .hero-avatar {
                    width: 48px;
                    height: 48px;
                    border-radius: 50%;
                    background: var(--primary);
                    color: white;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 20px;
                    font-weight: 600;
                    flex-shrink: 0;
                }

                .hero-content {
                    flex: 1;
                    min-width: 0;
                }

                .hero-greeting {
                    font-weight: 600;
                    font-size: 16px;
                    color: var(--text);
                    margin: 0 0 2px 0;
                    line-height: 1.4;
                }

                .hero-tagline {
                    font-size: 14px;
                    color: var(--muted);
                    line-height: 1.4;
                }

                .block-announcement h4 {
                    margin: 0 0 8px 0;
                    color: var(--primary);
                    font-size: 16px;
                    font-weight: 600;
                    line-height: 1.4;
                }

                .block-announcement p {
                    margin: 0;
                    font-size: 14px;
                    color: var(--text);
                    line-height: 1.6;
                }

                .block-announcement a {
                    color: var(--primary);
                    text-decoration: underline;
                    font-size: 14px;
                }

                .quick-actions-grid {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 8px;
                    margin-top: 4px;
                }

                .quick-action-btn {
                    flex: 1 0 calc(50% - 4px);
                    min-width: 80px;
                    padding: 10px 12px;
                    background: #f9fafb;
                    border: 1px solid var(--border);
                    border-radius: 10px;
                    font-size: 13px;
                    cursor: pointer;
                    color: var(--text);
                    font-weight: 500;
                    text-align: center;
                    transition: all 0.15s ease;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    gap: 2px;
                }

                .quick-action-btn:hover {
                    background: var(--primary);
                    color: white;
                    border-color: var(--primary);
                }

                .quick-action-btn:active {
                    transform: scale(0.97);
                }

                .quick-action-btn .icon {
                    font-size: 16px;
                    margin-bottom: 2px;
                }

                .quick-action-btn .label {
                    font-size: 12px;
                    line-height: 1.4;
                    overflow: hidden;
                    text-overflow: ellipsis;
                    display: -webkit-box;
                    -webkit-line-clamp: 2;
                    -webkit-box-orient: vertical;
                }

                .ask-anything-block {
                    position: relative;
                }

                .ask-anything-block input {
                    width: 100%;
                    box-sizing: border-box;
                    padding: 12px 16px;
                    border: 1px solid var(--border);
                    border-radius: 10px;
                    font-size: 14px;
                    outline: none;
                    background: white;
                    color: var(--text);
                    transition: border-color 0.15s ease;
                }

                .ask-anything-block input:focus {
                    border-color: var(--primary);
                    box-shadow: 0 0 0 2px rgb(var(--primary-rgb) / 0.2);
                }

                .ask-anything-block input::placeholder {
                    color: var(--muted);
                }

                .contact-actions-list {
                    display: flex;
                    flex-direction: column;
                    gap: 8px;
                }

                .contact-btn {
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 8px;
                    padding: 12px 16px;
                    border: 1px solid var(--border);
                    border-radius: 10px;
                    background: white;
                    cursor: pointer;
                    color: var(--text);
                    font-weight: 500;
                    text-decoration: none;
                    font-size: 14px;
                    transition: all 0.15s ease;
                }

                .contact-btn:hover {
                    background: #f9fafb;
                    border-color: var(--primary);
                    color: var(--primary);
                }

                .contact-btn:active {
                    transform: scale(0.97);
                }

                .contact-btn .icon {
                    font-size: 16px;
                }

                .contact-btn .label {
                    flex: 1;
                    min-width: 0;
                    overflow: hidden;
                    text-overflow: ellipsis;
                    white-space: nowrap;
                }

                .contact-btn .secondary {
                    font-size: 12px;
                    color: var(--muted);
                }

                .featured-cards {
                    display: flex;
                    overflow-x: auto;
                    gap: 12px;
                    padding-bottom: 8px;
                    scrollbar-width: thin;
                }

                .featured-cards::-webkit-scrollbar {
                    height: 6px;
                }

                .featured-cards::-webkit-scrollbar-track {
                    background: #f1f5f9;
                }

                .featured-cards::-webkit-scrollbar-thumb {
                    background: #cbd5e1;
                    border-radius: 3px;
                }

                .featured-card {
                    flex: 0 0 auto;
                    width: 160px;
                    border: 1px solid var(--border);
                    border-radius: 10px;
                    overflow: hidden;
                    background: white;
                    transition: all 0.15s ease;
                }

                .featured-card:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.1), 0 2px 4px -2px rgb(0 0 0 / 0.08);
                    border-color: var(--primary);
                }

                .featured-card:active {
                    transform: translateY(0);
                }

                .featured-card-content {
                    padding: 12px;
                }

                .featured-card h5 {
                    margin: 0 0 6px 0;
                    font-size: 14px;
                    font-weight: 600;
                    color: var(--text);
                    line-height: 1.4;
                }

                .featured-card p {
                    margin: 0;
                    font-size: 12px;
                    color: var(--muted);
                    line-height: 1.4;
                }

                /* Chat View */
                .chat-view {
                    background: var(--bg);
                    flex: 1;
                    display: flex;
                    flex-direction: column;
                }

                .messages {
                    flex: 1 0 auto;
                    overflow-y: auto;
                    padding: 16px;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    margin-bottom: 4px;
                    scrollbar-width: thin;
                }

                .messages::-webkit-scrollbar {
                    width: 6px;
                }

                .messages::-webkit-scrollbar-track {
                    background: #f1f5f9;
                }

                .messages::-webkit-scrollbar-thumb {
                    background: #cbd5e1;
                    border-radius: 3px;
                }

                .message {
                    max-width: 85%;
                    width: fit-content;
                    padding: 10px 14px;
                    border-radius: 14px;
                    font-size: 14px;
                    line-height: 1.5;
                    word-wrap: break-word;
                }

                .message.user {
                    align-self: flex-end;
                    background: var(--primary);
                    color: white;
                    border-bottom-right-radius: 4px;
                }

                .message.assistant {
                    align-self: flex-start;
                    background: white;
                    color: var(--text);
                    border: 1px solid var(--border);
                    border-bottom-left-radius: 4px;
                }

                .input-area {
                    flex-shrink: 0;
                    padding: 12px 16px;
                    background: white;
                    border-top: 1px solid var(--border);
                    display: flex;
                    gap: 8px;
                    align-items: flex-end;
                }

                .input-area input {
                    flex: 1;
                    min-width: 0;
                    padding: 10px 14px;
                    border: 1px solid var(--border);
                    border-radius: 20px;
                    outline: none;
                    font-size: 14px;
                    transition: border-color 0.15s ease, box-shadow 0.15s ease;
                    background: white;
                    color: var(--text);
                }

                .input-area input:focus {
                    border-color: var(--primary);
                    box-shadow: 0 0 0 2px rgb(var(--primary-rgb) / 0.2);
                }

                .input-area input::placeholder {
                    color: var(--muted);
                }

                .input-area button {
                    flex-shrink: 0;
                    background: var(--primary);
                    color: white;
                    border: none;
                    border-radius: 50%;
                    width: 36px;
                    height: 36px;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    transition: all 0.15s ease;
                }

                .input-area button:hover {
                    background: var(--primary);
                    opacity: 0.9;
                }

                .input-area button:active {
                    transform: scale(0.95);
                }

                .input-area button:disabled {
                    opacity: 0.5;
                    cursor: not-allowed;
                }

                /* Chat Rich Blocks */
                .rich-cards {
                    display: flex;
                    flex-direction: column;
                    gap: 6px;
                    margin: 6px 0;
                    width: 100%;
                }

                .rich-card {
                    display: flex;
                    flex-direction: row;
                    align-items: flex-start;
                    gap: 10px;
                    background: white;
                    border: 1px solid var(--border);
                    border-radius: 10px;
                    padding: 8px 10px;
                    overflow: hidden;
                    cursor: pointer;
                    transition: border-color 0.15s ease, transform 0.15s ease;
                }

                .rich-card:hover {
                    border-color: var(--primary);
                    transform: translateY(-1px);
                }

                .rich-card img {
                    width: 72px;
                    height: 52px;
                    min-width: 72px;
                    object-fit: contain;
                    background: #f8fafc;
                    border: 1px solid rgba(0, 0, 0, 0.06);
                    border-radius: 6px;
                    padding: 2px;
                    flex-shrink: 0;
                }

                .offering-ext-link {
                    align-self: flex-start;
                    margin-top: 3px;
                    font-size: 11px;
                    font-weight: 600;
                    color: var(--primary);
                    text-decoration: none;
                }

                .offering-ext-link:hover {
                    text-decoration: underline;
                }

                .rich-offering-body {
                    flex: 1;
                    min-width: 0;
                    display: flex;
                    flex-direction: column;
                    gap: 2px;
                }

                .rich-card h4 {
                    margin: 0;
                    font-size: 13px;
                    font-weight: 600;
                    line-height: 1.3;
                    color: var(--primary);
                }

                .rich-card p {
                    margin: 0;
                    font-size: 12px;
                    color: var(--text);
                    line-height: 1.35;
                    display: -webkit-box;
                    -webkit-line-clamp: 2;
                    -webkit-box-orient: vertical;
                    overflow: hidden;
                }

                .chips {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 6px;
                    margin-top: 8px;
                }

                .chip {
                    padding: 6px 10px;
                    border-radius: 12px;
                    background: white;
                    border: 1px solid var(--primary);
                    color: var(--primary);
                    font-size: 12px;
                    font-weight: 500;
                    cursor: pointer;
                    transition: all 0.15s ease;
                }

                .chip:hover {
                    background: var(--primary);
                    color: white;
                }

                .chip:active {
                    transform: scale(0.97);
                }

                .chip.used {
                    opacity: 0.5;
                    pointer-events: none;
                }

                .status {
                    font-size: 12px;
                    color: var(--muted);
                    text-align: center;
                    margin: 4px 0;
                    min-height: 16px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                }

                /* Skeleton Loader */
                .skeleton {
                    background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
                    background-size: 200% 100%;
                    animation: loading 1.5s infinite ease-in-out;
                    border-radius: 4px;
                }

                @keyframes loading {
                    0% {
                        background-position: 200% 0;
                    }
                    100% {
                        background-position: -200% 0;
                    }
                }

                .skeleton-text {
                    height: 16px;
                    margin: 4px 0;
                }

                .skeleton-text-lg {
                    height: 20px;
                    width: 80%;
                    margin: 4px 0;
                }

                .skeleton-avatar {
                    width: 48px;
                    height: 48px;
                    border-radius: 50%;
                }

                /* Responsive adjustments */
                @media (max-width: 480px) {
                    .widget-container {
                        bottom: 0;
                        right: 0;
                        width: 100vw;
                        height: 100dvh;
                        max-width: 100%;
                        border-radius: 0;
                        margin: 0;
                    }

                    .panel {
                        width: 100%;
                        height: 100%;
                        border-radius: 0;
                        max-height: 100dvh;
                    }

                    .header {
                        padding-top: calc(env(safe-area-inset-top) + 12px);
                        padding-bottom: env(safe-area-inset-bottom) + 12px;
                    }

                    .home-gradient {
                        height: 100px;
                    }

                    .blocks-container {
                        margin-top: 100px;
                    }
                }

                /* RTL support */
                [dir="rtl"] .quick-action-btn {
                    flex-direction: column-reverse;
                }

                [dir="rtl"] .contact-btn {
                    flex-direction: row-reverse;
                }
            </style>

            <div class="widget-container">
                <div class="panel">
                    <div class="header">
                        <div>
                            <div class="header-title" id="headerTitle">Support</div>
                            <div class="header-subtitle">AI Assistant</div>
                        </div>
                        <button class="close-btn" aria-label="Close" id="closeBtn">
                            <svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor"><path d="M19 6.41L17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 12.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12 19 6.41z"/></svg>
                        </button>
                    </div>

                    <div class="view home-view active" id="homeView">
                        <div class="home-gradient"></div>
                        <div class="blocks-container" id="homeBlocks">
                            <!-- Skeleton loader -->
                            <div class="block skeleton">
                                <div class="skeleton-text" style="width: 60px;"></div>
                                <div class="skeleton-text" style="width: 40px;"></div>
                            </div>
                        </div>
                    </div>

                    <div class="view chat-view" id="chatView">
                        <div class="messages" id="messages"></div>
                        <div class="chips" id="chatChips"></div>
                        <div class="status" id="chatStatus"></div>
                        <form class="input-area" id="chatForm">
                            <input type="text" id="chatInput" placeholder="Type a message..." autocomplete="off" aria-label="Message text">
                            <button type="submit" id="sendBtn" aria-label="Send">
                                <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"></path></svg>
                            </button>
                        </form>
                    </div>

                    <div class="tab-bar">
                        <button class="tab-btn active" data-tab="home" aria-label="Home Tab" id="homeTab">
                            Home
                        </button>
                        <button class="tab-btn" data-tab="chat" aria-label="Chat Tab" id="chatTab">
                            Chat
                            <div class="unread-badge" id="unreadBadge"></div>
                        </button>
                    </div>
                </div>
                <button class="launcher" aria-label="Open chat" id="launcherBtn">
                    <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z"/></svg>
                </button>
            </div>
        `;

        this.panelEl = this.shadowRoot.querySelector('.panel');
        this.homeViewEl = this.shadowRoot.getElementById('homeView');
        this.chatViewEl = this.shadowRoot.getElementById('chatView');
        this.homeBlocksEl = this.shadowRoot.getElementById('homeBlocks');
        this.messagesEl = this.shadowRoot.getElementById('messages');
        this.chatChipsEl = this.shadowRoot.getElementById('chatChips');
        this.chatStatusEl = this.shadowRoot.getElementById('chatStatus');
        this.chatInput = this.shadowRoot.getElementById('chatInput');
        this.sendBtn = this.shadowRoot.getElementById('sendBtn');
        this.unreadBadge = this.shadowRoot.getElementById('unreadBadge');
        this.homeTabBtn = this.shadowRoot.getElementById('homeTab');
        this.chatTabBtn = this.shadowRoot.getElementById('chatTab');
        this.closeBtn = this.shadowRoot.getElementById('closeBtn');
        this.launcherBtn = this.shadowRoot.getElementById('launcherBtn');
        this.headerTitleEl = this.shadowRoot.getElementById('headerTitle');
        this.launcherBtn = this.shadowRoot.getElementById('launcherBtn');
    }

    applyBrandColors() {
        if (this.config && this.config.branding) {
            const brand = this.config.branding;

            // Update CSS variables
            if (brand.primary_color) {
                this.shadowRoot.host.style.setProperty('--primary', brand.primary_color);
                // Calculate RGB for use in rgba()
                const rgb = this.hexToRgb(brand.primary_color);
                if (rgb) {
                    this.shadowRoot.host.style.setProperty('--primary-rgb', rgb);
                }
            }

            if (brand.bg_color) {
                this.shadowRoot.host.style.setProperty('--bg', brand.bg_color);
            }

            // Update header title from config
            if (brand.widget_title) {
                this.headerTitleEl.textContent = brand.widget_title;
            }

            // Update launcher icon if specified
            // This would be handled by the widget configuration
        }
    }

    hexToRgb(hex) {
        const shorthandRegex = /^#?([a-f\d])([a-f\d])([a-f\d])$/i;
        hex = hex.replace(shorthandRegex, (m, r, g, b) => r + r + g + g + b + b);

        const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
        return result ? `${parseInt(result[1], 16)}, ${parseInt(result[2], 16)}, ${parseInt(result[3], 16)}` : null;
    }

    setupEventListeners() {
        this.launcherBtn.addEventListener('click', () => {
            this.isOpen = !this.isOpen;
            this.panelEl.classList.toggle('open', this.isOpen);
            if (this.isOpen && this.activeTab === 'chat') {
                this.chatInput.focus();
                this.hasUnread = false;
                this.updateTabBar();
            }
        });

        this.closeBtn.addEventListener('click', () => {
            this.isOpen = false;
            this.panelEl.classList.remove('open');
        });

        this.homeTabBtn.addEventListener('click', () => {
            this.switchTab('home');
        });

        this.chatTabBtn.addEventListener('click', () => {
            this.switchTab('chat');
        });

        this.chatFormEl = this.shadowRoot.getElementById('chatForm');
        this.chatFormEl.addEventListener('submit', async (e) => {
            e.preventDefault();
            const text = this.chatInput.value.trim();
            if (!text || !this.sessionToken) return;

            this.chatInput.value = '';
            this.chatInput.disabled = true;
            this.sendBtn.disabled = true;
            this.chatChipsEl.innerHTML = '';

            this.addMessage({ role: 'user', content: text });
            await this.sendMessage(text);

            this.chatInput.disabled = false;
            this.sendBtn.disabled = false;
            this.chatInput.focus();
        });
    }

    switchTab(tabId) {
        this.activeTab = tabId;
        this.homeTabBtn.classList.toggle('active', tabId === 'home');
        this.chatTabBtn.classList.toggle('active', tabId === 'chat');

        this.homeViewEl.classList.toggle('active', tabId === 'home');
        this.chatViewEl.classList.toggle('active', tabId === 'chat');

        if (tabId === 'chat') {
            this.hasUnread = false;
            this.updateTabBar();
            setTimeout(() => this.chatInput.focus(), 50);
            this.scrollToBottom();
        } else if (tabId === 'home') {
            // Refresh home blocks when switching to home tab
            this.fetchHomeBlocks();
        }
    }

    updateTabBar() {
        this.unreadBadge.classList.toggle('show', this.hasUnread && this.activeTab !== 'chat');
    }

    openChatWithText(text) {
        this.switchTab('chat');
        if (!this.isOpen) {
            this.isOpen = true;
            this.panelEl.classList.add('open');
        }

        this.chatInput.value = text;
        this.chatInput.focus();
    }

    renderHomeBlocks() {
        // Apply brand colors
        this.applyBrandColors();

        this.homeBlocksEl.innerHTML = '';

        if (this.homeBlocks.length === 0) {
            // Show empty state
            const emptyEl = document.createElement('div');
            emptyEl.className = 'block';
            emptyEl.innerHTML = `
                <div style="text-align: center; padding: 24px; color: var(--muted);">
                    <p style="margin: 0 0 8px 0;">No blocks configured</p>
                    <p style="margin: 0; font-size: 14px;">Add blocks in the dashboard to customize your home screen</p>
                </div>
            `;
            this.homeBlocksEl.appendChild(emptyEl);
            return;
        }

        for (const block of this.homeBlocks) {
            // Skip disabled blocks
            if (block.enabled === false) continue;

            // Check scheduling
            if (!this.isBlockScheduled(block)) continue;

            // Check page visibility
            if (!this.isBlockVisibleOnPage(block)) continue;

            const el = document.createElement('div');
            el.className = `block block-${block.type}`;

            // Add click tracking for analytics
            el.addEventListener('click', () => {
                this.trackBlockInteraction(block, 'click');
            });

            switch (block.type) {
                case 'hero':
                    el.innerHTML = this.renderHeroBlock(block);
                    break;
                case 'ask_anything':
                    el.className = 'ask-anything-block';
                    el.innerHTML = `<input type="text" placeholder="${this.getLocalizedPlaceholder(block.placeholder || 'Ask me anything...')}" readonly>`;
                    el.addEventListener('click', () => {
                        this.openChatWithText('');
                        this.trackBlockInteraction(block, 'click');
                    });
                    break;
                case 'announcement':
                    el.innerHTML = this.renderAnnouncementBlock(block);
                    if (block.url) {
                        el.style.cursor = 'pointer';
                        el.addEventListener('click', () => {
                            window.open(block.url, '_blank');
                            this.trackBlockInteraction(block, 'click');
                        });
                    }
                    break;
                case 'quick_actions':
                    el.appendChild(this.renderQuickActionsBlock(block));
                    break;
                case 'featured_items':
                    el.appendChild(this.renderFeaturedItemsBlock(block));
                    break;
                case 'info_status':
                    el.innerHTML = this.renderInfoStatusBlock(block);
                    break;
                case 'contact_actions':
                    el.appendChild(this.renderContactActionsBlock(block));
                    break;
                case 'faq_list':
                    el.innerHTML = this.renderFaqListBlock(block);
                    break;
                case 'link_cards':
                    el.appendChild(this.renderLinkCardsBlock(block));
                    break;
                case 'resume_conversation':
                    el.innerHTML = this.renderResumeConversationBlock(block);
                    el.addEventListener('click', () => {
                        this.openChatWithText(block.label || 'Continue our conversation');
                        this.trackBlockInteraction(block, 'click');
                    });
                    break;
                default:
                    el.innerHTML = `<div class="block" style="text-align: center; padding: 16px; color: var(--muted);">
                        <p>Unsupported block type: ${block.type}</p>
                    </div>`;
            }

            this.homeBlocksEl.appendChild(el);
        }

        // Add analytics for impressions
        this.trackBlockImpressions();
    }

    isBlockScheduled(block) {
        if (!block.schedule) return true;

        const now = new Date();
        // Support ISO-8601 window {start, end} from backend widget_home.py
        if (block.schedule.start) {
            const startDt = new Date(block.schedule.start);
            if (!Number.isNaN(startDt.getTime()) && now < startDt) {
                return false;
            }
        }
        if (block.schedule.end) {
            const endDt = new Date(block.schedule.end);
            if (!Number.isNaN(endDt.getTime()) && now >= endDt) {
                return false;
            }
        }

        const day = now.getDay();
        const time = now.toTimeString().slice(0, 5);
        if (block.schedule.days && !block.schedule.days.includes(day)) {
            return false;
        }
        if (block.schedule.start_time && block.schedule.end_time) {
            if (time < block.schedule.start_time || time > block.schedule.end_time) {
                return false;
            }
        }

        return true;
    }

    isBlockVisibleOnPage(block) {
        if (!block.page_visibility) return true;

        const currentPath = window.location.pathname;

        // Check if block should be hidden on specific pages
        if (block.page_visibility.hide_on_pages) {
            if (block.page_visibility.hide_on_pages.includes(currentPath)) {
                return false;
            }
        }

        // Check if block should only be shown on specific pages
        if (block.page_visibility.show_only_on_pages) {
            if (!block.page_visibility.show_only_on_pages.includes(currentPath)) {
                return false;
            }
        }

        return true;
    }

    getLocalizedPlaceholder(placeholder) {
        // In a real implementation, this would use the config's language
        return placeholder;
    }

    renderHeroBlock(block) {
        const avatarInit = this.config?.branding?.avatar_initials || 'AI';
        const greeting = this.config?.greeting || block.greeting || 'Hi there!';
        const tagline = block.tagline || '';

        return `
            <div class="hero-avatar">${avatarInit}</div>
            <div>
                <div class="hero-greeting">${this.escapeHtml(greeting)}</div>
                <div class="hero-tagline">${this.escapeHtml(tagline)}</div>
            </div>
        `;
    }

    renderAnnouncementBlock(block) {
        return `
            <h4>${this.escapeHtml(block.title)}</h4>
            <p>${this.escapeHtml(block.body)}</p>
            ${block.url ? `<a href="${this.escapeHtml(block.url)}" target="_blank" rel="noopener">Learn more →</a>` : ''}
        `;
    }

    renderQuickActionsBlock(block) {
        const grid = document.createElement('div');
        grid.className = 'quick-actions-grid';

        for (const action of (block.actions || [])) {
            const btn = document.createElement('button');
            btn.className = 'quick-action-btn';
            btn.innerHTML = `
                <span class="icon">${this.getIconForAction(action.type) || '🚀'}</span>
                <span class="label">${this.escapeHtml(action.label)}</span>
                ${action.secondary ? `<span class="secondary">${this.escapeHtml(action.secondary)}</span>` : ''}
            `;

            btn.addEventListener('click', async () => {
                this.openChatWithText(action.label || '');
                this.chatInput.value = '';
                this.addMessage({ role: 'user', content: action.label || '' });
                this.chatInput.disabled = true;
                this.sendBtn.disabled = true;
                await this.sendMessage(action.label || '');
                this.chatInput.disabled = false;
                this.sendBtn.disabled = false;
                this.trackBlockInteraction(block, 'click', action);
            });

            grid.appendChild(btn);
        }

        return grid;
    }

    renderFeaturedItemsBlock(block) {
        const wrapper = document.createElement('div');
        const titleText = block.title || 'Featured Products & Services';
        wrapper.innerHTML = `<h4 style="margin: 0 0 8px 0;">${this.escapeHtml(titleText)}</h4>`;

        const scroll = document.createElement('div');
        scroll.className = 'featured-offerings featured-cards';

        for (const item of (block.items || [])) {
            const card = document.createElement('div');
            card.className = 'featured-offering-card featured-card';
            const cImgSrc = item.image || item.image_url || '';
            const cImg = cImgSrc ? `<img src="${this.escapeHtml(cImgSrc)}" alt="${this.escapeHtml(item.name || '')}" loading="lazy" onerror="this.remove()" />` : '';
            const category = item.entity_type || item.type || 'Product';
            card.innerHTML = `
                ${cImg}
                <div class="featured-card-content">
                    <span class="offering-badge" style="display:inline-block; font-size:9px; font-weight:700; text-transform:uppercase; letter-spacing:0.5px; background:rgba(79, 126, 255, 0.12); color:var(--primary); padding:2px 6px; border-radius:4px; margin-bottom:4px;">${this.escapeHtml(category.toUpperCase())}</span>
                    <h5>${this.escapeHtml(item.name)}</h5>
                    <p>${this.escapeHtml(item.description || '')}</p>
                    ${item.price_min ? `<div style="margin-top: 6px; font-size: 12px; font-weight: 500; color: var(--primary);">From ${this.escapeHtml(item.currency || '₹')} ${this.escapeHtml(item.price_min.toString())}</div>` : ''}
                </div>
            `;

            card.addEventListener('click', async () => {
                await this._askAboutOffering(item);
                this.trackBlockInteraction(block, 'click', item);
            });

            scroll.appendChild(card);
        }

        wrapper.appendChild(scroll);
        return wrapper;
    }

    renderInfoStatusBlock(block) {
        return `
            <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                ${block.items ? block.items.map(item => `
                    <div style="display: flex; align-items: center; gap: 4px; min-width: 80px;">
                        <span style="font-size: 14px; font-weight: 600; color: var(--primary);">${this.escapeHtml(item.value || '')}</span>
                        <span style="font-size: 12px; color: var(--muted);">${this.escapeHtml(item.label || '')}</span>
                    </div>
                `).join('') : ''}
            </div>
        `;
    }

    renderContactActionsBlock(block) {
        const list = document.createElement('div');
        list.className = 'contact-actions-list';

        for (const act of (block.actions || [])) {
            const btn = document.createElement('button');
            btn.className = 'contact-btn';

            // Determine icon based on action type
            let icon = '📞';
            if (act.type === 'whatsapp') icon = '💬';
            else if (act.type === 'call') icon = '📞';
            else if (act.type === 'email') icon = '📧';
            else if (act.type === 'sms') icon = '💭';

            btn.innerHTML = `
                <span class="icon">${icon}</span>
                <span class="label">${this.escapeHtml(act.label)}</span>
                ${act.secondary ? `<span class="secondary">${this.escapeHtml(act.secondary)}</span>` : ''}
            `;

            // Build the actual URL/action
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                let url = act.value || '#';

                // If this is a dynamic action that needs to be built
                if (act.type === 'whatsapp' && this.config?.contacts?.phone) {
                    const message = encodeURIComponent(act.message_template || this.config?.contacts?.message_template || '');
                    const phone = this.config.contacts.phone.replace(/[^\d+]/g, '');
                    url = `https://wa.me/${phone}?text=${message}`;
                } else if (act.type === 'call' && this.config?.contacts?.phone) {
                    const phone = this.config.contacts.phone.replace(/[^\d+]/g, '');
                    url = `tel:${phone}`;
                } else if (act.type === 'email' && this.config?.contacts?.email) {
                    url = `mailto:${this.config.contacts.email}`;
                }

                if (url !== '#') {
                    window.open(url, '_blank');
                }

                this.trackBlockInteraction(block, 'click', act);
            });

            list.appendChild(btn);
        }

        return list;
    }

    renderFaqListBlock(block) {
        return `
            <div style="border-top: 1px solid var(--border); padding-top: 12px;">
                <h4 style="margin: 0 0 8px 0; font-size: 16px; font-weight: 600; color: var(--primary);">Frequently Asked Questions</h4>
                ${block.items ? block.items.map((item, index) => `
                    <div style="margin-bottom: 12px; padding-bottom: 12px; border-bottom: 1px solid #f0f0f0;">
                        <div style="font-weight: 500; color: var(--text);">${this.escapeHtml(item.question)}</div>
                        <div style="font-size: 13px; color: var(--muted); line-height: 1.5;">${this.escapeHtml(item.answer)}</div>
                    </div>
                `).join('') : ''}
            </div>
        `;
    }

    renderLinkCardsBlock(block) {
        const wrapper = document.createElement('div');
        wrapper.innerHTML = '<h4 style="margin: 0 0 8px 0;">Quick Links</h4>';

        const grid = document.createElement('div');
        grid.className = 'quick-actions-grid';

        for (const link of (block.links || [])) {
            const btn = document.createElement('button');
            btn.className = 'quick-action-btn';
            btn.innerHTML = `
                <span class="icon">🔗</span>
                <span class="label">${this.escapeHtml(link.title)}</span>
            `;

            btn.addEventListener('click', () => {
                window.open(link.url, '_blank');
                this.trackBlockInteraction(block, 'click', link);
            });

            grid.appendChild(btn);
        }

        wrapper.appendChild(grid);
        return wrapper;
    }

    renderResumeConversationBlock(block) {
        return `
            <div style="text-align: center;">
                <div style="font-size: 14px; font-weight: 500; color: var(--text); margin-bottom: 4px;">
                    ${this.escapeHtml(block.label || 'Continue our conversation')}
                </div>
                <div style="font-size: 12px; color: var(--muted);">
                    Tap to jump back into our last chat
                </div>
            </div>
        `;
    }

    getIconForAction(type) {
        const icons = {
            'plan_visit': '📅',
            'schedule': '📅',
            'book': '📖',
            'reserve': '🏨',
            'order': '🛒',
            'buy': '💳',
            'donate': '❤️',
            'subscribe': '📧',
            'follow': '👥',
            'share': '📤',
            'learn_more': '📚',
            'get_started': '🚀',
            'sign_up': '✨',
            'login': '🔑',
            'contact': '📞',
            'help': '❓',
            'support': '💬',
            'feedback': '💭',
            'review': '⭐',
            'rate': '🌟'
        };

        return icons[type] || '🚀';
    }

    formatMessageHtml(text) {
        const escaped = this.escapeHtml(text || '').replace(/\n/g, '<br />');
        return escaped.replace(/(https?:\/\/[^\s<>"')]+[^\s<>"').,;!?])/g, (url) => {
            return `<a href="${url}" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:underline;word-break:break-word;">${url}</a>`;
        });
    }

    async _askAboutOffering(item) {
        if (!item || (this.chatInput && this.chatInput.disabled)) return;
        const category = item.entity_type || item.type || 'Item';
        const q = `Tell me more about ${item.name || 'this ' + category.toLowerCase()}`;
        const offeringContext = {
            id: item.id || item.name,
            name: item.name,
            entity_type: category,
            description: item.description || '',
            image_url: item.image || item.image_url || null,
            price_min: item.price_min || null,
            currency: item.currency || '₹',
            attributes: item.attributes || {}
        };
        this.openChatWithText('');
        this.chatInput.value = '';
        this.addMessage({
            role: 'user',
            content: q,
            offering: offeringContext,
            product: offeringContext
        });
        this.chatInput.disabled = true;
        this.sendBtn.disabled = true;
        try {
            await this.sendMessage(q, offeringContext);
        } finally {
            this.chatInput.disabled = false;
            this.sendBtn.disabled = false;
        }
    }

    addMessage(msg) {
        this.messages.push(msg);
        const div = document.createElement('div');
        div.className = `message ${msg.role}`;

        let offeringHtml = '';
        const offering = msg.offering || msg.product;
        if (offering) {
            const pType = offering.entity_type || 'Product';
            const pImgUrl = offering.image_url || offering.image || '';
            const pImg = pImgUrl ? `<img src="${this.escapeHtml(pImgUrl)}" style="width:56px; height:42px; object-fit:contain; background:rgba(255,255,255,0.92); border-radius:6px; margin-bottom:6px;" alt="${this.escapeHtml(offering.name || '')}" onerror="this.remove()" />` : '';
            const pDesc = offering.description ? `<div style="font-size:11px; opacity:0.9; margin-top:3px;">${this.escapeHtml(offering.description)}</div>` : '';
            offeringHtml = `
                <div style="background:rgba(255,255,255,0.18); border-radius:8px; padding:8px 10px; margin-bottom:8px; border:1px solid rgba(255,255,255,0.25); text-align:left;">
                    ${pImg}
                    <span style="display:inline-block; font-size:9px; font-weight:700; text-transform:uppercase; letter-spacing:0.5px; background:rgba(255,255,255,0.25); padding:2px 6px; border-radius:4px; margin-bottom:4px;">${this.escapeHtml(pType.toUpperCase())}</span>
                    <div style="font-size:13px; font-weight:600; color:#fff;">${this.escapeHtml(offering.name || '')}</div>
                    ${pDesc}
                </div>
            `;
        }

        div.innerHTML = `${offeringHtml}<div>${this.formatMessageHtml(msg.content)}</div>`;
        this.messagesEl.appendChild(div);
        this.scrollToBottom();
        return div;
    }

    addRichBlocks(blocks) {
        for (const block of blocks) {
            if (block.type === 'text') {
                this.addMessage({ role: 'assistant', content: block.content });
            } else if (block.type === 'summary_confirm') {
                this.addMessage({ role: 'assistant', content: block.content });
            } else if (block.type === 'chips') {
                this.addChips(block.options || []);
            } else if (block.type === 'stepper') {
                const container = document.createElement('div');
                container.className = 'chips';
                const min = Number(block.min ?? 1);
                const max = Number(block.max ?? 30);
                const def = Number(block.default ?? min);
                const row = document.createElement('div');
                row.style.cssText = 'display:flex;align-items:center;gap:8px;margin-top:6px;';
                const input = document.createElement('input');
                input.type = 'number';
                input.min = String(min);
                input.max = String(max);
                input.value = String(def);
                input.style.cssText = 'width:76px;padding:6px 8px;border:1px solid #d1d5db;border-radius:8px;';
                const submit = document.createElement('button');
                submit.className = 'chip';
                submit.textContent = 'Confirm';
                submit.addEventListener('click', async () => {
                    container.remove();
                    this.addMessage({ role: 'user', content: input.value });
                    await this.sendMessage(input.value);
                });
                row.appendChild(input);
                row.appendChild(submit);
                container.appendChild(row);
                this.messagesEl.appendChild(container);
            } else if (block.type === 'date_range') {
                const container = document.createElement('div');
                container.className = 'chips';
                const input = document.createElement('input');
                input.type = 'date';
                input.style.cssText = 'padding:6px 8px;border:1px solid #d1d5db;border-radius:8px;';
                const submit = document.createElement('button');
                submit.className = 'chip';
                submit.textContent = 'Select date';
                submit.addEventListener('click', async () => {
                    if (!input.value) return;
                    container.remove();
                    this.addMessage({ role: 'user', content: input.value });
                    await this.sendMessage(input.value);
                });
                container.appendChild(input);
                container.appendChild(submit);
                this.messagesEl.appendChild(container);
            } else if (block.type === 'itinerary') {
                const container = document.createElement('div');
                container.className = 'rich-offerings rich-cards';
                for (const day of (block.days || [])) {
                    const card = document.createElement('div');
                    card.className = 'rich-offering-item rich-card';
                    card.style.flexDirection = 'column';
                    card.style.gap = '4px';
                    const itemsHtml = (day.items || []).map(it =>
                        `<div style="font-size:12px;margin:4px 0;"><strong>${this.escapeHtml(it.time || '')}</strong>: ${this.escapeHtml(it.name || it.id || '')}${it.reason ? ` — ${this.escapeHtml(it.reason)}` : ''}</div>`
                    ).join('');
                    card.innerHTML = `<div class="rich-offering-body"><h4>Day ${this.escapeHtml(String(day.day || ''))}: ${this.escapeHtml(day.title || '')}</h4>${itemsHtml}</div>`;
                    container.appendChild(card);
                }
                this.messagesEl.appendChild(container);
            } else if (block.type === 'offerings' || block.type === 'products' || block.type === 'services' || block.type === 'cards') {
                const container = document.createElement('div');
                container.className = 'rich-offerings rich-cards';
                for (const item of (block.items || [])) {
                    const card = document.createElement('div');
                    card.className = 'rich-offering-item rich-card';
                    const category = item.entity_type || item.type || 'Item';
                    const rImg = (item.image || item.image_url) ? `<img src="${this.escapeHtml(item.image || item.image_url)}" alt="${this.escapeHtml(item.name || '')}" loading="lazy" onerror="this.remove()" />` : '';
                    const locText = item.location && (item.location.landmark || item.location.address)
                        ? `<div style="margin-top:2px;font-size:11px;color:var(--muted);">${this.escapeHtml(item.location.landmark || item.location.address)}</div>`
                        : '';
                    const priceLabel = item.price_min
                        ? `From ${this.escapeHtml(item.currency || '₹')} ${this.escapeHtml(item.price_min.toString())}`
                        : (item.attributes && item.attributes.show_price_on_request ? 'Price on request' : '');
                    const rawUrl = item.url || (item.contact && item.contact.website) || (item.attributes && (item.attributes.url || item.attributes.website)) || '';
                    const safeUrl = /^https?:\/\//i.test(String(rawUrl)) ? String(rawUrl) : '';
                    const rLink = safeUrl ? `<a class="offering-ext-link" href="${this.escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">Open link ↗</a>` : '';
                    card.innerHTML = `
                        ${rImg}
                        <div class="rich-offering-body">
                            <span style="display:inline-block; align-self:flex-start; font-size:9px; font-weight:700; text-transform:uppercase; letter-spacing:0.4px; background:rgba(79, 126, 255, 0.12); color:var(--primary); padding:1px 5px; border-radius:4px; margin-bottom:1px;">${this.escapeHtml(category.toUpperCase())}</span>
                            <h4>${this.escapeHtml(item.name)}</h4>
                            ${item.description ? `<p>${this.escapeHtml(item.description)}</p>` : ''}
                            ${locText}
                            ${priceLabel ? `<div style="margin-top: 2px; font-size: 11px; font-weight: 600; color: var(--primary);">${priceLabel}</div>` : ''}
                            ${rLink}
                        </div>
                    `;
                    const extLink = card.querySelector('.offering-ext-link');
                    if (extLink) {
                        extLink.addEventListener('click', (e) => e.stopPropagation());
                    }
                    card.addEventListener('click', () => {
                        this._askAboutOffering(item);
                    });
                    container.appendChild(card);
                }
                this.messagesEl.appendChild(container);
            } else if (block.type === 'contact_actions') {
                const container = document.createElement('div');
                container.className = 'contact-chips-row';
                container.style.display = 'flex';
                container.style.gap = '8px';
                container.style.marginTop = '8px';
                for (const act of (block.actions || []).slice(0, 2)) {
                    const btn = document.createElement('a');
                    btn.className = 'chip';
                    btn.href = act.url || act.value || '#';
                    btn.target = '_blank';
                    btn.textContent = act.label;
                    btn.style.display = 'inline-block';
                    btn.style.textDecoration = 'none';
                    container.appendChild(btn);
                }
                this.messagesEl.appendChild(container);
            }
        }
        this.scrollToBottom();
    }

    addChips(chips) {
        this.chatChipsEl.innerHTML = '';
        for (const chip of chips) {
            const btn = document.createElement('button');
            btn.className = 'chip';
            btn.textContent = chip.label;
            btn.addEventListener('click', async () => {
                btn.classList.add('used');
                this.chatChipsEl.innerHTML = '';
                this.chatInput.disabled = true;
                this.sendBtn.disabled = true;

                this.addMessage({ role: 'user', content: chip.label });
                await this.sendMessage(chip.label);

                this.chatInput.disabled = false;
                this.sendBtn.disabled = false;
            });
            this.chatChipsEl.appendChild(btn);
        }
    }

    scrollToBottom() {
        this.messagesEl.scrollTop = this.messagesEl.scrollHeight;
    }

    async sendMessage(text, offeringContext = null) {
        try {
            const payload = {
                message: text,
                page_context: {
                    page_url: window.location.href,
                    page_title: document.title,
                    path: window.location.pathname,
                },
            };
            if (offeringContext) {
                payload.offering_context = offeringContext;
                payload.product_context = offeringContext;
            }
            const res = await fetch(`${this.apiBase}/v1/widget/stream`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Widget-Public-Key': this.tenantKey,
                    'Authorization': `Bearer ${this.sessionToken}`
                },
                body: JSON.stringify(payload)
            });

            if (!res.ok) {
                console.error("Chat failed");
                return;
            }

            const reader = res.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let sseBuffer = '';
            let streamText = '';
            let streamEl = null;
            let blocksReceived = false;

            const removeStreamEl = () => {
                if (streamEl && streamEl.parentNode) {
                    streamEl.remove();
                }
                streamEl = null;
            };

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                sseBuffer += decoder.decode(value, { stream: true });
                const lines = sseBuffer.split('\n');
                sseBuffer = lines.pop() || '';

                for (const rawLine of lines) {
                    const line = rawLine.trimEnd();
                    if (!line) {
                        this.currentEvent = '';
                        continue;
                    }
                    if (line.startsWith('event:')) {
                        this.currentEvent = line.substring(6).trim();
                    } else if (line.startsWith('data:')) {
                        const dataStr = line.substring(5).trim();
                        if (!dataStr) continue;

                        try {
                            const data = JSON.parse(dataStr);

                            if (this.currentEvent === 'status') {
                                this.chatStatusEl.textContent = data.text || data.node || '';
                            } else if (this.currentEvent === 'delta' && typeof data.text === 'string' && !blocksReceived) {
                                this.hideTyping();
                                streamText += data.text;
                                if (!streamEl) {
                                    streamEl = this.addMessage({ role: 'assistant', content: streamText });
                                } else {
                                    const target = streamEl.querySelector('div:last-child') || streamEl;
                                    target.innerHTML = this.formatMessageHtml(streamText);
                                    this.scrollToBottom();
                                }
                            } else if (this.currentEvent === 'blocks') {
                                blocksReceived = true;
                                removeStreamEl();
                                this.hideTyping();
                                this.chatStatusEl.textContent = '';
                                this.addRichBlocks(data.blocks || []);
                            } else if (this.currentEvent === 'error') {
                                removeStreamEl();
                                this.hideTyping();
                                this.chatStatusEl.textContent = '';
                                this.addMessage({ role: 'assistant', content: data.message || 'Something went wrong. Please try again.' });
                            } else if (this.currentEvent === 'done') {
                                this.lastTraceId = data.trace_id || null;
                                this.hideTyping();
                                this.chatStatusEl.textContent = '';
                            }
                        } catch (e) { }
                    }
                }
            }
        } catch (e) {
            console.error("Stream error", e);
        }
    }

    trackBlockInteraction(block, interactionType, item = null) {
        // In a real implementation, this would send analytics to the backend
        console.log('Block interaction:', {
            tenant: this.tenantKey,
            block_type: block.type,
            block_id: block.id,
            interaction: interactionType,
            item: item ? item.id || item.name : null,
            timestamp: new Date().toISOString()
        });
    }

    trackBlockImpressions() {
        // Track that blocks were shown
        this.homeBlocks.filter(block => block.enabled !== false).forEach(block => {
            if (this.isBlockScheduled(block) && this.isBlockVisibleOnPage(block)) {
                console.log('Block impression:', {
                    tenant: this.tenantKey,
                    block_type: block.type,
                    block_id: block.id,
                    timestamp: new Date().toISOString()
                });
            }
        });
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

customElements.define('smart-agent-widget', SmartAgentWidget);

// Auto-inject
(function () {
    const scriptTag = document.currentScript;
    let tenant = 'wk_test';
    let api = 'http://localhost:8000';

    if (scriptTag) {
        tenant = scriptTag.getAttribute('data-tenant') || tenant;
        api = scriptTag.getAttribute('data-api') || api;
    }

    // Defer widget creation until DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', () => {
            const widget = document.createElement('smart-agent-widget');
            widget.setAttribute('data-tenant', tenant);
            widget.setAttribute('data-api', api);
            document.body.appendChild(widget);
        });
    } else {
        const widget = document.createElement('smart-agent-widget');
        widget.setAttribute('data-tenant', tenant);
        widget.setAttribute('data-api', api);
        document.body.appendChild(widget);
    }
})();