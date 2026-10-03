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
        this.apiBase = this.getAttribute('data-api') || '';
    }

    async connectedCallback() {
        this.render();
        this.setupEventListeners();
        await this.initSession();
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
                this.homeBlocks = JSON.parse(cached).blocks;
                this.renderHomeBlocks();
            } catch (e) { }
        }

        try {
            const url = new URL(`${this.apiBase}/v1/widget/home`, window.location.origin);
            url.searchParams.append('page_url', window.location.href);
            
            const res = await fetch(url.toString(), {
                headers: {
                    'X-Widget-Public-Key': this.tenantKey,
                    'Authorization': `Bearer ${this.sessionToken}`
                }
            });
            if (res.ok) {
                const data = await res.json();
                this.homeBlocks = data.blocks;
                localStorage.setItem(`sa_home_${this.tenantKey}`, JSON.stringify(data));
                this.renderHomeBlocks();
            }
        } catch (e) {
            console.error("Failed fetching home blocks", e);
        }
    }

    render() {
        this.shadowRoot.innerHTML = `
                                    <style>
                :host {
                    --primary: ${this.tenantConfig?.color || '#0052FF'};
                    --primary-dark: #003ECC;
                    --bg-app: #f9fafb;
                    --text-main: #111827;
                    --text-mute: #6b7280;
                    --white: #ffffff;
                    --border-light: rgba(0, 0, 0, 0.05);
                    --shadow-sm: 0 2px 8px rgba(0, 0, 0, 0.04);
                    --shadow-md: 0 8px 24px rgba(0, 0, 0, 0.08);
                    --shadow-lg: 0 12px 48px rgba(0, 0, 0, 0.15);
                    --radius-sm: 8px;
                    --radius-md: 16px;
                    --radius-lg: 20px;
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                }

                @media (prefers-reduced-motion: reduce) {
                    * {
                        transition: none !important;
                        animation: none !important;
                    }
                }

                /* Container & Launcher */
                .widget-container {
                    position: ${this.getAttribute('data-inline') === 'true' ? 'absolute' : 'fixed'};
                    bottom: 24px;
                    right: 24px;
                    z-index: ${this.getAttribute('data-inline') === 'true' ? '50' : '999999'};
                    display: flex;
                    flex-direction: column;
                    align-items: flex-end;
                }

                .launcher {
                    width: 60px;
                    height: 60px;
                    border-radius: 50%;
                    background: var(--primary);
                    color: var(--white);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    cursor: pointer;
                    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.15);
                    transition: transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1), box-shadow 0.3s ease;
                    border: none;
                }
                .launcher:hover {
                    transform: scale(1.05) translateY(-2px);
                    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
                }
                .launcher svg {
                    width: 30px;
                    height: 30px;
                    fill: currentColor;
                }

                /* Main Panel */
                .panel {
                    display: none;
                    width: 380px;
                    height: 680px;
                    max-height: calc(100vh - 120px);
                    background: var(--bg-app);
                    border-radius: var(--radius-md);
                    box-shadow: var(--shadow-lg);
                    margin-bottom: 20px;
                    flex-direction: column;
                    overflow: hidden;
                    color: var(--text-main);
                    animation: slideUp 0.4s cubic-bezier(0.16, 1, 0.3, 1) forwards;
                    transform-origin: bottom right;
                }
                .panel.open {
                    display: flex;
                }

                @keyframes slideUp {
                    from { opacity: 0; transform: scale(0.95) translateY(20px); }
                    to { opacity: 1; transform: scale(1) translateY(0); }
                }

                /* Header Area */
                .header {
                    background: linear-gradient(135deg, var(--primary) 0%, var(--primary-dark) 100%);
                    color: var(--white);
                    padding: 32px 24px 48px 24px;
                    display: flex;
                    justify-content: space-between;
                    align-items: flex-start;
                    position: relative;
                }
                .header-content {
                    display: flex;
                    align-items: center;
                    gap: 16px;
                }
                .header-avatar {
                    width: 56px;
                    height: 56px;
                    border-radius: 50%;
                    background: rgba(255, 255, 255, 0.2);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 24px;
                    font-weight: 600;
                    color: #fff;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    border: 2px solid rgba(255,255,255,0.4);
                }
                .header-text {
                    display: flex;
                    flex-direction: column;
                    gap: 4px;
                }
                .header-title {
                    font-weight: 700;
                    font-size: 20px;
                    letter-spacing: -0.02em;
                }
                .header-subtitle {
                    font-size: 14px;
                    opacity: 0.9;
                }
                .close-btn {
                    background: rgba(255,255,255,0.1);
                    border: none;
                    border-radius: 50%;
                    color: var(--white);
                    cursor: pointer;
                    width: 32px;
                    height: 32px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 20px;
                    transition: background 0.2s;
                }
                .close-btn:hover {
                    background: rgba(255,255,255,0.2);
                }

                /* Tab Bar (Floating) */
                .tab-bar {
                    display: flex;
                    background: var(--white);
                    margin: -24px 24px 0 24px;
                    border-radius: var(--radius-sm);
                    box-shadow: var(--shadow-sm);
                    position: relative;
                    z-index: 10;
                    padding: 4px;
                }
                .tab-btn {
                    flex: 1;
                    padding: 10px 0;
                    background: transparent;
                    border: none;
                    border-radius: 6px;
                    font-size: 14px;
                    font-weight: 600;
                    color: var(--text-mute);
                    cursor: pointer;
                    transition: all 0.2s;
                    position: relative;
                }
                .tab-btn:hover {
                    color: var(--text-main);
                }
                .tab-btn.active {
                    color: var(--primary);
                    background: rgba(0, 0, 0, 0.03);
                }
                .unread-badge {
                    display: none;
                    position: absolute;
                    top: 8px;
                    right: 20%;
                    width: 8px;
                    height: 8px;
                    background: #EF4444; /* red */
                    border-radius: 50%;
                    box-shadow: 0 0 0 2px var(--white);
                }
                .unread-badge.show {
                    display: block;
                }

                /* Views */
                .view {
                    display: none;
                    flex: 1;
                    overflow-y: auto;
                    background: var(--bg-app);
                    flex-direction: column;
                }
                .view.active {
                    display: flex;
                    animation: fadeIn 0.3s ease;
                }

                @keyframes fadeIn {
                    from { opacity: 0; }
                    to { opacity: 1; }
                }

                /* Home View */
                .blocks-container {
                    padding: 20px 24px 32px 24px;
                    display: flex;
                    flex-direction: column;
                    gap: 20px;
                }

                /* Home Blocks (Cards) */
                .block {
                    background: var(--white);
                    border-radius: var(--radius-md);
                    padding: 20px;
                    box-shadow: var(--shadow-md);
                    border: 1px solid var(--border-light);
                    transition: transform 0.2s, box-shadow 0.2s;
                }
                .block:hover {
                    transform: translateY(-2px);
                    box-shadow: var(--shadow-lg);
                }

                .block-hero {
                    display: flex;
                    align-items: center;
                    gap: 16px;
                    background: transparent;
                    border: none;
                    box-shadow: none;
                    padding: 0;
                }
                .block-hero:hover {
                    transform: none;
                    box-shadow: none;
                }
                .hero-avatar {
                    width: 56px;
                    height: 56px;
                    border-radius: 50%;
                    object-fit: cover;
                    border: 3px solid var(--white);
                    box-shadow: var(--shadow-sm);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    background: var(--primary);
                    color: var(--white);
                    font-weight: 700;
                    font-size: 22px;
                    flex-shrink: 0;
                }
                .hero-text h3 {
                    margin: 0;
                    font-size: 18px;
                    font-weight: 700;
                    color: var(--text-main);
                }
                .hero-text p {
                    margin: 4px 0 0 0;
                    color: var(--text-mute);
                    font-size: 14px;
                    line-height: 1.4;
                }

                .block-announcement h4 {
                    margin: 0 0 8px 0;
                    color: var(--text-main);
                    font-weight: 700;
                    font-size: 16px;
                }
                .block-announcement p {
                    margin: 0;
                    font-size: 14px;
                    color: var(--text-mute);
                    line-height: 1.5;
                }

                /* Quick Actions */
                .quick-actions-grid {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 10px;
                }
                .quick-action-btn {
                    background: var(--white);
                    border: 1px solid rgba(0,0,0,0.1);
                    border-radius: 100px;
                    padding: 10px 18px;
                    font-size: 14px;
                    font-weight: 500;
                    cursor: pointer;
                    color: var(--primary);
                    transition: all 0.2s;
                    display: inline-flex;
                    align-items: center;
                    box-shadow: var(--shadow-sm);
                }
                .quick-action-btn:hover {
                    background: var(--primary);
                    color: var(--white);
                    border-color: var(--primary);
                    transform: translateY(-1px);
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                }

                /* Search/Ask Input block */
                .ask-anything-block input {
                    width: 100%;
                    box-sizing: border-box;
                    padding: 14px 16px;
                    background: var(--bg-app);
                    border: 1px solid rgba(0,0,0,0.08);
                    border-radius: var(--radius-sm);
                    font-size: 15px;
                    color: var(--text-main);
                    outline: none;
                    transition: border-color 0.2s, box-shadow 0.2s;
                }
                .ask-anything-block input:focus {
                    border-color: var(--primary);
                    background: var(--white);
                    box-shadow: 0 0 0 3px rgba(0, 82, 255, 0.1);
                }
                .ask-anything-block input::placeholder {
                    color: var(--text-mute);
                }

                /* Contact Buttons (WhatsApp/Phone) */
                .contact-actions-list {
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                }
                .contact-btn {
                    padding: 14px 20px;
                    border: 1px solid var(--border-light);
                    border-radius: 12px;
                    background: var(--white);
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 10px;
                    color: var(--text-main);
                    font-weight: 600;
                    font-size: 15px;
                    text-decoration: none;
                    transition: all 0.2s ease;
                    box-shadow: 0 2px 8px rgba(0,0,0,0.04);
                }
                .contact-btn:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 6px 16px rgba(0,0,0,0.08);
                    border-color: var(--border-dark);
                }
                .contact-btn-whatsapp {
                    color: #128C7E;
                    background: #E8F5E9;
                    border-color: #C8E6C9;
                }
                .contact-btn-whatsapp:hover {
                    background: #C8E6C9;
                }
                .contact-btn-phone {
                    color: #007AFF;
                    background: #E3F2FD;
                    border-color: #BBDEFB;
                }
                .contact-btn-phone:hover {
                    background: #BBDEFB;
                }

                /* Featured Cards */
                .featured-cards {
                    display: flex;
                    overflow-x: auto;
                    gap: 16px;
                    padding-bottom: 12px;
                    scrollbar-width: none;
                }
                .featured-cards::-webkit-scrollbar {
                    display: none;
                }
                .featured-card {
                    min-width: 200px;
                    border: 1px solid var(--border-light);
                    border-radius: var(--radius-md);
                    padding: 20px;
                    background: var(--white);
                    cursor: pointer;
                    transition: all 0.2s;
                    box-shadow: var(--shadow-sm);
                }
                .featured-card:hover {
                    border-color: var(--primary);
                    box-shadow: var(--shadow-md);
                    transform: translateY(-2px);
                }
                .featured-card h5 { margin: 0 0 8px 0; font-size: 15px; font-weight: 600; color: var(--text-main); }
                .featured-card p { margin: 0; font-size: 14px; color: var(--text-mute); line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }

                /* Chat View */
                .messages {
                    flex: 1;
                    padding: 24px;
                    overflow-y: auto;
                    display: flex;
                    flex-direction: column;
                    gap: 16px;
                }
                
                .message-wrapper {
                    display: flex;
                    flex-direction: column;
                    width: 100%;
                    animation: slideUpMsg 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
                }
                
                @keyframes slideUpMsg {
                    from { opacity: 0; transform: translateY(10px); }
                    to { opacity: 1; transform: translateY(0); }
                }

                .message-wrapper.user {
                    align-items: flex-end;
                }
                .message-wrapper.assistant {
                    align-items: flex-start;
                }

                .message {
                    max-width: 85%;
                    padding: 14px 18px;
                    border-radius: var(--radius-lg);
                    font-size: 15px;
                    line-height: 1.5;
                    position: relative;
                }
                .message.user {
                    background: var(--primary);
                    color: var(--white);
                    border-bottom-right-radius: 4px;
                    box-shadow: var(--shadow-sm);
                }
                .message.assistant {
                    background: var(--white);
                    color: var(--text-main);
                    border: 1px solid var(--border-light);
                    border-bottom-left-radius: 4px;
                    box-shadow: var(--shadow-sm);
                }
                
                /* Chat Input Area */
                .input-area {
                    padding: 16px 24px;
                    background: var(--white);
                    border-top: 1px solid rgba(0,0,0,0.05);
                    display: flex;
                    gap: 12px;
                    align-items: center;
                    position: sticky;
                    bottom: 0;
                }
                .input-area input {
                    flex: 1;
                    padding: 14px 20px;
                    background: var(--bg-app);
                    border: 1px solid transparent;
                    color: var(--text-main);
                    border-radius: 100px;
                    outline: none;
                    font-size: 15px;
                    transition: border-color 0.2s, background 0.2s;
                }
                .input-area input:focus {
                    background: var(--white);
                    border-color: var(--primary);
                    box-shadow: 0 0 0 3px rgba(0, 82, 255, 0.1);
                }
                .input-area input::placeholder {
                    color: var(--text-mute);
                }
                .input-area button {
                    background: var(--primary);
                    color: var(--white);
                    border: none;
                    border-radius: 50%;
                    width: 44px;
                    height: 44px;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    transition: transform 0.2s, box-shadow 0.2s;
                    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
                }
                .input-area button:hover {
                    transform: scale(1.05);
                    box-shadow: 0 6px 16px rgba(0, 0, 0, 0.15);
                }
                .input-area button:disabled {
                    opacity: 0.5;
                    cursor: not-allowed;
                    transform: none;
                }
                .input-area button svg {
                    width: 20px;
                    height: 20px;
                    fill: currentColor;
                }
                
                /* Chat Chips & Rich Blocks */
                .rich-cards {
                    display: flex;
                    flex-direction: column;
                    gap: 10px;
                    margin-top: 12px;
                    width: 100%;
                }
                .rich-card {
                    background: var(--white);
                    border: 1px solid var(--border-light);
                    border-radius: var(--radius-sm);
                    padding: 16px;
                    box-shadow: var(--shadow-sm);
                }
                .rich-card h4 { margin: 0 0 6px 0; font-size: 15px; color: var(--text-main); font-weight: 700; }
                .rich-card p { margin: 0; font-size: 14px; color: var(--text-mute); }
                
                .chips {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 8px;
                    margin-top: 12px;
                    padding: 0 24px 8px 24px;
                }
                .chip {
                    padding: 10px 18px;
                    border-radius: 100px;
                    background: var(--white);
                    border: 1px solid var(--primary);
                    color: var(--primary);
                    font-size: 14px;
                    font-weight: 500;
                    cursor: pointer;
                    transition: all 0.2s;
                    box-shadow: var(--shadow-sm);
                }
                .chip:hover {
                    background: var(--primary);
                    color: var(--white);
                    transform: translateY(-1px);
                }
                .chip.used {
                    opacity: 0.5;
                    pointer-events: none;
                    background: transparent;
                    color: var(--text-mute);
                    border-color: var(--border-light);
                    box-shadow: none;
                }
                
                .status {
                    font-size: 12px;
                    color: var(--text-mute);
                    text-align: center;
                    margin-bottom: 12px;
                    height: 16px;
                }

                /* Typing Indicator */
                .typing-indicator {
                    display: inline-flex;
                    align-items: center;
                    gap: 4px;
                    padding: 14px 18px;
                    background: var(--white);
                    border: 1px solid var(--border-light);
                    border-radius: var(--radius-lg);
                    border-bottom-left-radius: 4px;
                    box-shadow: var(--shadow-sm);
                }
                .typing-dot {
                    width: 6px;
                    height: 6px;
                    background: var(--text-mute);
                    border-radius: 50%;
                    animation: typingPulse 1.4s infinite ease-in-out both;
                }
                .typing-dot:nth-child(1) { animation-delay: -0.32s; }
                .typing-dot:nth-child(2) { animation-delay: -0.16s; }
                @keyframes typingPulse {
                    0%, 80%, 100% { transform: scale(0); opacity: 0.5; }
                    40% { transform: scale(1); opacity: 1; }
                }

                @media (max-width: 480px) {
                    .panel {
                        width: 100%;
                        height: 100vh;
                        max-height: 100vh;
                        bottom: 0;
                        right: 0;
                        border-radius: 0;
                        margin-bottom: 0;
                    }
                    .header {
                        border-radius: 0;
                        padding: 24px 20px 40px 20px;
                    }
                    .tab-bar {
                        margin: -20px 20px 0 20px;
                    }
                    .widget-container {
                        bottom: 0;
                        right: 0;
                        width: 100%;
                    }
                    .launcher {
                        position: absolute;
                        bottom: 20px;
                        right: 20px;
                    }
                }
            </style>
            
            <div class="widget-container">
                <div class="panel">
                    <div class="header">
                        <div class="header-content">
                            <div class="header-avatar" id="headerAvatar">AI</div>
                            <div class="header-text">
                                <div class="header-title" id="headerTitle">Welcome</div>
                                <div class="header-subtitle" id="headerSubtitle">We typically reply in a few minutes</div>
                            </div>
                        </div>
                        <button class="close-btn" aria-label="Close">
                            <svg viewBox="0 0 24 24" fill="none"><path d="M18 6L6 18M6 6l12 12" stroke-linecap="round" stroke-linejoin="round"/></svg>
                        </button>
                    </div>
                    
                    <div class="view home-view active" id="homeView">
                        <div class="home-gradient"></div>
                        <div class="blocks-container" id="homeBlocks">
                            <!-- Skeleton loader -->
                            <div class="block" style="height: 60px; opacity: 0.5;">Loading...</div>
                        </div>
                    </div>

                    <div class="view chat-view" id="chatView">
                        <div class="messages" id="messages"></div>
                        <div class="chips" id="chatChips"></div>
                        <div class="status" id="chatStatus"></div>
                        <form class="input-area" id="chatForm">
                            <input type="text" id="chatInput" placeholder="Write a message..." autocomplete="off" aria-label="Message text">
                            <button type="submit" id="sendBtn" aria-label="Send">
                                <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"></path></svg>
                            </button>
                        </form>
                    </div>

                    <div class="tab-bar">
                        <button class="tab-btn active" data-tab="home" aria-label="Home Tab">
                            Home
                        </button>
                        <button class="tab-btn" data-tab="chat" aria-label="Chat Tab">
                            Chat
                            <div class="unread-badge" id="unreadBadge"></div>
                        </button>
                    </div>
                </div>
                <button class="launcher" aria-label="Open chat">
                    <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>
                    </svg>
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
        this.headerTitle = this.shadowRoot.getElementById('headerTitle');
    }

    setupEventListeners() {
        this.shadowRoot.querySelector('.launcher').addEventListener('click', () => {
            this.isOpen = !this.isOpen;
            this.panelEl.classList.toggle('open', this.isOpen);
            if (this.isOpen && this.activeTab === 'chat') {
                this.chatInput.focus();
                this.hasUnread = false;
                this.updateTabBar();
            }
        });

        this.shadowRoot.querySelector('.close-btn').addEventListener('click', () => {
            this.isOpen = false;
            this.panelEl.classList.remove('open');
        });

        const tabs = this.shadowRoot.querySelectorAll('.tab-btn');
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                const target = tab.getAttribute('data-tab');
                this.switchTab(target);
            });
        });

        this.shadowRoot.getElementById('chatForm').addEventListener('submit', async (e) => {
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
        this.shadowRoot.querySelectorAll('.tab-btn').forEach(btn => {
            btn.classList.toggle('active', btn.getAttribute('data-tab') === tabId);
        });
        
        this.homeViewEl.classList.toggle('active', tabId === 'home');
        this.chatViewEl.classList.toggle('active', tabId === 'chat');

        if (tabId === 'chat') {
            this.hasUnread = false;
            this.updateTabBar();
            setTimeout(() => this.chatInput.focus(), 50);
            this.scrollToBottom();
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

    updateConfig(newConfig, newBlocks) {
        if (newConfig) this.config = newConfig;
        if (newBlocks) this.homeBlocks = newBlocks;
        this.renderHomeBlocks();
        if (this.config && this.config.branding && this.config.branding.persona_name) {
            if (this.headerTitle) this.headerTitle.textContent = this.config.branding.persona_name;
        }
    }


    updateConfig(newConfig, newBlocks) {
        if (newConfig) this.config = newConfig;
        if (newBlocks) this.homeBlocks = newBlocks;
        this.renderHomeBlocks();
        if (this.config && this.config.branding && this.config.branding.persona_name) {
            if (this.headerTitle) this.headerTitle.textContent = this.config.branding.persona_name;
        }
    }

    renderHomeBlocks() {
        if (this.config && this.config.branding) {
            const brand = this.config.branding;
            if (brand.primary_color) {
                this.style.setProperty('--primary', brand.primary_color);
            }
            if (brand.bg_color) {
                this.style.setProperty('--bg', brand.bg_color);
            }
        }

        if (this.config && this.config.branding && this.config.branding.persona_name) {
            const headerTitle = this.shadowRoot.getElementById('headerTitle');
            const headerAvatar = this.shadowRoot.getElementById('headerAvatar');
            if (headerTitle) {
                headerTitle.textContent = this.config.branding.persona_name;
            }
            if (headerAvatar) {
                headerAvatar.textContent = this.config.branding.avatar_initials || 'AI';
            }
        }

        this.homeBlocksEl.innerHTML = '';
        for (const block of this.homeBlocks) {
            const el = document.createElement('div');
            el.className = `block block-${block.type}`;
            
            switch (block.type) {
                case 'hero':
                    el.innerHTML = `
                        <div class="hero-avatar">${this.config?.branding?.avatar_initials || 'AI'}</div>
                        <div>
                            <div style="font-weight:600; font-size:16px;">${this.config?.greeting || 'Hi there!'}</div>
                            <div style="font-size:14px; opacity:0.8;">${block.tagline || ''}</div>
                        </div>
                    `;
                    break;
                case 'ask_anything':
                    el.className = 'ask-anything-block';
                    el.innerHTML = `<input type="text" placeholder="${block.placeholder || 'Ask me anything...'}" readonly>`;
                    el.addEventListener('click', () => {
                        this.openChatWithText('');
                    });
                    break;
                case 'announcement':
                    el.innerHTML = `
                        <h4>${block.title}</h4>
                        <p>${block.body}</p>
                    `;
                    if (block.url) {
                        el.style.cursor = 'pointer';
                        el.addEventListener('click', () => window.open(block.url, '_blank'));
                    }
                    break;
                case 'quick_actions':
                    const grid = document.createElement('div');
                    grid.className = 'quick-actions-grid';
                    for (const action of (block.actions || [])) {
                        const btn = document.createElement('button');
                        btn.className = 'quick-action-btn';
                        btn.textContent = action.label;
                        btn.addEventListener('click', async () => {
                            this.openChatWithText(action.label);
                            this.chatInput.value = '';
                            this.addMessage({ role: 'user', content: action.label });
                            this.chatInput.disabled = true;
                            this.sendBtn.disabled = true;
                            await this.sendMessage(action.label);
                            this.chatInput.disabled = false;
                            this.sendBtn.disabled = false;
                        });
                        grid.appendChild(btn);
                    }
                    el.appendChild(grid);
                    break;
                case 'featured_items':
                    if (block.title) {
                        el.innerHTML = `<h4 style="margin: 0 0 8px 0;">${block.title}</h4>`;
                    }
                    const scroll = document.createElement('div');
                    scroll.className = 'featured-cards';
                    for (const item of (block.items || [])) {
                        const c = document.createElement('div');
                        c.className = 'featured-card';
                        c.innerHTML = `
                            <h5>${item.name}</h5>
                            <p>${item.description ? item.description.substring(0,60) + '...' : ''}</p>
                        `;
                        c.addEventListener('click', () => this.openChatWithText(`Tell me more about ${item.name}`));
                        scroll.appendChild(c);
                    }
                    el.appendChild(scroll);
                    break;
                case 'contact_actions':
                    const list = document.createElement('div');
                    list.className = 'contact-actions-list';
                    for (const act of (block.actions || [])) {
                        const a = document.createElement('a');
                        a.className = `contact-btn contact-btn-${act.kind || 'link'}`;
                        a.href = act.url || '#';
                        a.target = '_blank';
                        a.textContent = act.label;
                        list.appendChild(a);
                    }
                    el.appendChild(list);
                    break;
                case 'resume_conversation':
                    el.innerHTML = `
                        <div style="display:flex; justify-content:space-between; align-items:center; cursor:pointer;">
                            <div>
                                <h4 style="margin:0 0 4px 0;">${block.title || 'Resume Conversation'}</h4>
                                <p style="margin:0; font-size:14px; color:#6b7280;">${block.subtitle || ''}</p>
                            </div>
                            <svg viewBox="0 0 24 24" width="20" height="20" fill="#9ca3af"><path d="M8.59 16.59L13.17 12 8.59 7.41 10 6l6 6-6 6-1.41-1.41z"/></svg>
                        </div>
                    `;
                    el.addEventListener('click', () => {
                        this.switchTab('chat');
                        if (!this.isOpen) {
                            this.isOpen = true;
                            this.panelEl.classList.add('open');
                        }
                    });
                    break;
                case 'info_status':
                    el.innerHTML = `
                        <h4 style="margin:0 0 4px 0;">${block.title || ''}</h4>
                        <p style="margin:0; font-size:14px; color:#6b7280;">${block.body || ''}</p>
                    `;
                    break;
                case 'link_cards':
                    if (block.title) {
                        el.innerHTML = `<h4 style="margin: 0 0 8px 0;">${block.title}</h4>`;
                    }
                    const linksGrid = document.createElement('div');
                    linksGrid.style.display = 'flex';
                    linksGrid.style.flexDirection = 'column';
                    linksGrid.style.gap = '8px';
                    for (const link of (block.links || [])) {
                        const c = document.createElement('a');
                        c.style.display = 'flex';
                        c.style.alignItems = 'center';
                        c.style.textDecoration = 'none';
                        c.style.color = 'var(--text)';
                        c.style.padding = '12px';
                        c.style.border = '1px solid #e5e7eb';
                        c.style.borderRadius = '8px';
                        c.href = link.url || '#';
                        c.target = link.url ? '_blank' : '_self';
                        c.innerHTML = `
                            <div style="flex:1;">
                                <div style="font-weight:500; font-size:14px;">${link.title}</div>
                                ${link.subtitle ? `<div style="font-size:12px; color:#6b7280;">${link.subtitle}</div>` : ''}
                            </div>
                            <svg viewBox="0 0 24 24" width="16" height="16" fill="#9ca3af"><path d="M8.59 16.59L13.17 12 8.59 7.41 10 6l6 6-6 6-1.41-1.41z"/></svg>
                        `;
                        linksGrid.appendChild(c);
                    }
                    el.appendChild(linksGrid);
                    break;
                case 'faq_list':
                    if (block.title) {
                        el.innerHTML = `<h4 style="margin: 0 0 8px 0;">${block.title}</h4>`;
                    }
                    const faqList = document.createElement('div');
                    faqList.style.display = 'flex';
                    faqList.style.flexDirection = 'column';
                    faqList.style.gap = '8px';
                    for (const q of (block.questions || [])) {
                        const btn = document.createElement('button');
                        btn.style.textAlign = 'left';
                        btn.style.padding = '8px 12px';
                        btn.style.background = '#f9fafb';
                        btn.style.border = 'none';
                        btn.style.borderRadius = '8px';
                        btn.style.cursor = 'pointer';
                        btn.textContent = q;
                        btn.addEventListener('click', async () => {
                            this.openChatWithText(q);
                            this.chatInput.value = '';
                            this.addMessage({ role: 'user', content: q });
                            this.chatInput.disabled = true;
                            this.sendBtn.disabled = true;
                            await this.sendMessage(q);
                            this.chatInput.disabled = false;
                            this.sendBtn.disabled = false;
                        });
                        faqList.appendChild(btn);
                    }
                    el.appendChild(faqList);
                    break;
                default:
                    el.innerHTML = `<em>Unsupported block: ${block.type}</em>`;
            }
            this.homeBlocksEl.appendChild(el);
        }
    }

    showTyping() {
        if (this.typingIndicator) return;
        this.typingIndicator = document.createElement('div');
        this.typingIndicator.className = 'message-wrapper assistant';
        this.typingIndicator.innerHTML = `
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        `;
        this.messagesEl.appendChild(this.typingIndicator);
        this.scrollToBottom();
    }

    hideTyping() {
        if (this.typingIndicator) {
            this.typingIndicator.remove();
            this.typingIndicator = null;
        }
    }

    addMessage(msg) {
        this.messages.push(msg);
        const wrapper = document.createElement('div');
        wrapper.className = `message-wrapper ${msg.role}`;
        const div = document.createElement('div');
        div.className = `message ${msg.role}`;
        div.textContent = msg.content;
        wrapper.appendChild(div);
        this.messagesEl.appendChild(wrapper);
        this.scrollToBottom();
        return div;
    }

    addRichBlocks(blocks) {
        for (const block of blocks) {
            if (block.type === 'text') {
                this.addMessage({ role: 'assistant', content: block.content });
            } else if (block.type === 'chips') {
                this.addChips(block.options);
            } else if (block.type === 'cards') {
                const container = document.createElement('div');
                container.className = 'rich-cards';
                for (const item of (block.items || [])) {
                    const card = document.createElement('div');
                    card.className = 'rich-card';
                    card.innerHTML = `
                        <h4>${item.name}</h4>
                        <p>${item.description || ''}</p>
                        <div style="margin-top:4px; font-weight:bold; font-size:12px;">
                            ${item.price_min ? `From ${item.currency} ${item.price_min}` : 'Price on request'}
                        </div>
                    `;
                    container.appendChild(card);
                }
                this.messagesEl.appendChild(container);
            } else if (block.type === 'contact_actions') {
                const container = document.createElement('div');
                container.className = 'rich-cards';
                for (const act of (block.actions || [])) {
                    const btn = document.createElement('a');
                    btn.className = `contact-btn contact-btn-${act.kind || 'link'}`;
                    btn.href = act.url || act.value || '#';
                    btn.target = '_blank';
                    btn.textContent = act.label;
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

  
  async submitFeedback(rating) {
    this.setState({ feedbackSubmitted: true, showFeedback: false });
    try {
      await fetch(`${this.dataset.api}/v1/widget/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Session-Token": this.session },
        body: JSON.stringify({ rating, tags: [], trigger: "manual" })
      });
    } catch (e) {
      console.error("Failed to submit feedback", e);
    }
  }
  
  async sendMessage(text) {
        try {
            this.showTyping();
            const res = await fetch(`${this.apiBase}/v1/widget/stream`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Widget-Public-Key': this.tenantKey,
                    'Authorization': `Bearer ${this.sessionToken}`
                },
                body: JSON.stringify({ message: text })
            });

            if (!res.ok) {
                console.error("Chat failed");
                this.hideTyping();
                return;
            }

            const reader = res.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let currentText = '';
            let isThinking = true;

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                
                const chunk = decoder.decode(value, { stream: true });
                const lines = chunk.split('\n');
                
                for (const line of lines) {
                    if (line.startsWith('event: ')) {
                        this.currentEvent = line.substring(7).trim();
                    } else if (line.startsWith('data: ')) {
                        const dataStr = line.substring(6).trim();
                        if (!dataStr) continue;
                        
                        try {
                            const data = JSON.parse(dataStr);
                            
                            if (this.currentEvent === 'status') {
                                this.chatStatusEl.textContent = data.text || data.node;
                            } else if (this.currentEvent === 'blocks') {
                                this.hideTyping();
                                this.chatStatusEl.textContent = '';
                                this.addRichBlocks(data.blocks);
                            } else if (this.currentEvent === 'done') {
                                this.hideTyping();
                                this.chatStatusEl.textContent = '';
                            }
                        } catch(e) { }
                    }
                }
            }
        } catch (e) {
            console.error("Stream error", e);
        } finally {
            this.hideTyping();
        }
    }
}

customElements.define('smart-agent-widget', SmartAgentWidget);

// Auto-inject
(function() {
    const scriptTag = document.currentScript;
    if (!scriptTag) return;

    const tenant = scriptTag.getAttribute('data-tenant');
    if (!tenant) return; // Only auto-inject if the script has data-tenant

    const api = scriptTag.getAttribute('data-api') || '';
    
    const widget = document.createElement('smart-agent-widget');
    widget.setAttribute('data-tenant', tenant);
    widget.setAttribute('data-api', api);
    document.body.appendChild(widget);
})();
