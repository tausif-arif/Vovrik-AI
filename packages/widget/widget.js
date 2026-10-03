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
                    --primary: #C9504A; /* default, overriden by config later */
                    --primary-fade: linear-gradient(180deg, var(--primary) 0%, #ffffff 100%);
                    --bg: #FCEDE2;
                    --text: #1f2937;
                    --radius: 16px;
                    --shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.15);
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                }

                @media (prefers-reduced-motion: reduce) {
                    * {
                        transition: none !important;
                        animation: none !important;
                    }
                }

                .widget-container {
                    position: ${this.getAttribute('data-inline') === 'true' ? 'absolute' : 'fixed'};
                    bottom: 20px;
                    right: 20px;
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
                    color: white;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    cursor: pointer;
                    box-shadow: var(--shadow);
                    transition: transform 0.2s;
                    border: none;
                }

                .launcher:hover {
                    transform: scale(1.05);
                }
                
                .launcher svg {
                    width: 28px;
                    height: 28px;
                    fill: currentColor;
                }

                .panel {
                    display: none;
                    width: 380px;
                    height: 640px;
                    max-height: calc(100vh - 100px);
                    background: white;
                    border-radius: var(--radius);
                    box-shadow: var(--shadow);
                    margin-bottom: 20px;
                    flex-direction: column;
                    overflow: hidden;
                    border: 1px solid #e5e7eb;
                }

                .panel.open {
                    display: flex;
                }

                /* Header Area */
                .header {
                    background: var(--primary);
                    color: white;
                    padding: 16px;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    border-top-left-radius: var(--radius);
                    border-top-right-radius: var(--radius);
                }
                
                .header-title {
                    font-weight: 600;
                    font-size: 16px;
                }
                .header-subtitle {
                    font-size: 12px;
                    opacity: 0.9;
                }

                .close-btn {
                    background: transparent;
                    border: none;
                    color: white;
                    cursor: pointer;
                    font-size: 24px;
                    padding: 0;
                }

                /* Tab Bar */
                .tab-bar {
                    display: flex;
                    border-top: 1px solid #e5e7eb;
                    background: white;
                }
                .tab-btn {
                    flex: 1;
                    padding: 12px 0;
                    background: transparent;
                    border: none;
                    border-top: 2px solid transparent;
                    font-size: 14px;
                    font-weight: 500;
                    color: #6b7280;
                    cursor: pointer;
                    position: relative;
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
                    margin-right: -25px;
                    width: 8px;
                    height: 8px;
                    background: red;
                    border-radius: 50%;
                }
                .unread-badge.show {
                    display: block;
                }

                /* Views */
                .view {
                    display: none;
                    flex: 1;
                    overflow-y: auto;
                    background: #f9fafb;
                    flex-direction: column;
                }
                .view.active {
                    display: flex;
                }

                /* Home View */
                .home-view {
                    position: relative;
                    background: white;
                }
                .home-gradient {
                    position: absolute;
                    top: 0;
                    left: 0;
                    right: 0;
                    height: 200px;
                    background: var(--primary-fade);
                    opacity: 0.15;
                    z-index: 0;
                }
                .blocks-container {
                    padding: 16px;
                    z-index: 1;
                    position: relative;
                    display: flex;
                    flex-direction: column;
                    gap: 16px;
                }

                /* Blocks */
                .block {
                    background: white;
                    border-radius: 12px;
                    box-shadow: 0 4px 10px rgba(0, 0, 0, 0.05);
                    padding: 16px;
                    border: 1px solid #f3f4f6;
                }
                .block-hero {
                    display: flex;
                    align-items: center;
                    gap: 16px;
                    background: transparent;
                    box-shadow: none;
                    border: none;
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
                    font-weight: bold;
                }
                .block-announcement h4 {
                    margin: 0 0 8px 0;
                    color: var(--primary);
                }
                .block-announcement p {
                    margin: 0;
                    font-size: 14px;
                }
                .quick-actions-grid {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 8px;
                }
                .quick-action-btn {
                    background: #f3f4f6;
                    border: 1px solid #e5e7eb;
                    border-radius: 20px;
                    padding: 8px 12px;
                    font-size: 13px;
                    cursor: pointer;
                    color: var(--text);
                }
                .quick-action-btn:hover {
                    border-color: var(--primary);
                    color: var(--primary);
                }
                
                .ask-anything-block input {
                    width: 100%;
                    box-sizing: border-box;
                    padding: 12px;
                    border: 1px solid #d1d5db;
                    border-radius: 8px;
                    font-size: 14px;
                    outline: none;
                }
                .ask-anything-block input:focus {
                    border-color: var(--primary);
                }
                
                .contact-actions-list {
                    display: flex;
                    flex-direction: column;
                    gap: 8px;
                }
                .contact-btn {
                    padding: 12px;
                    border: 1px solid #e5e7eb;
                    border-radius: 8px;
                    background: white;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 8px;
                    color: var(--text);
                    font-weight: 500;
                    text-decoration: none;
                }
                .contact-btn:hover {
                    background: #f9fafb;
                }

                .featured-cards {
                    display: flex;
                    overflow-x: auto;
                    gap: 12px;
                    padding-bottom: 8px;
                }
                .featured-card {
                    min-width: 160px;
                    border: 1px solid #e5e7eb;
                    border-radius: 8px;
                    padding: 12px;
                }
                .featured-card h5 { margin: 0 0 4px 0; }
                .featured-card p { margin: 0; font-size: 12px; color: #6b7280; }

                /* Chat View */
                .chat-view {
                    background: var(--bg);
                }
                .messages {
                    flex: 1;
                    padding: 16px;
                    overflow-y: auto;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                }
                .message {
                    max-width: 85%;
                    padding: 10px 14px;
                    border-radius: 12px;
                    font-size: 14px;
                    line-height: 1.4;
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
                    border: 1px solid #e5e7eb;
                    border-bottom-left-radius: 4px;
                }
                .input-area {
                    padding: 16px;
                    background: white;
                    border-top: 1px solid #e5e7eb;
                    display: flex;
                    gap: 8px;
                }
                .input-area input {
                    flex: 1;
                    padding: 10px 14px;
                    border: 1px solid #d1d5db;
                    border-radius: 20px;
                    outline: none;
                    font-size: 14px;
                }
                .input-area button {
                    background: var(--primary);
                    color: white;
                    border: none;
                    border-radius: 50%;
                    width: 40px;
                    height: 40px;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                }
                .input-area button:disabled {
                    opacity: 0.5;
                    cursor: not-allowed;
                }
                
                /* Chat Rich Blocks */
                .rich-cards {
                    display: flex;
                    flex-direction: column;
                    gap: 10px;
                    margin-top: 8px;
                }
                .rich-card {
                    background: white;
                    border: 1px solid #e5e7eb;
                    border-radius: 8px;
                    padding: 12px;
                }
                .rich-card h4 { margin: 0 0 4px 0; font-size: 14px; color: var(--primary); }
                .rich-card p { margin: 0; font-size: 13px; color: #4b5563; }
                .chips {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 8px;
                    margin-top: 8px;
                    padding: 0 16px;
                }
                .chip {
                    padding: 8px 16px;
                    border-radius: 20px;
                    background: white;
                    border: 1px solid var(--primary);
                    color: var(--primary);
                    font-size: 13px;
                    cursor: pointer;
                }
                .chip.used {
                    opacity: 0.5;
                    pointer-events: none;
                }
                .status {
                    font-size: 12px;
                    color: #6b7280;
                    text-align: center;
                    margin-bottom: 8px;
                    height: 16px;
                }

                @media (max-width: 480px) {
                    .panel {
                        width: 100vw;
                        height: 100dvh;
                        max-height: 100dvh;
                        bottom: 0;
                        right: 0;
                        margin: 0;
                        border-radius: 0;
                    }
                    .header {
                        border-radius: 0;
                        padding-top: max(16px, env(safe-area-inset-top));
                    }
                }
            </style>
            
            <div class="widget-container">
                <div class="panel">
                    <div class="header">
                        <div>
                            <div class="header-title" id="headerTitle">Support</div>
                            <div class="header-subtitle">AI Assistant</div>
                        </div>
                        <button class="close-btn" aria-label="Close">&times;</button>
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
                    <svg viewBox="0 0 24 24"><path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z"/></svg>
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
                this.shadowRoot.host.style.setProperty('--primary', brand.primary_color);
            }
            if (brand.bg_color) {
                this.shadowRoot.host.style.setProperty('--bg', brand.bg_color);
            }
        }

        this.homeBlocksEl.innerHTML = '';
        for (const block of this.homeBlocks) {
            const el = document.createElement('div');
            el.className = \`block block-\${block.type}\`;
            
            switch (block.type) {
                case 'hero':
                    el.innerHTML = \`
                        <div class="hero-avatar">\${this.config?.branding?.avatar_initials || 'AI'}</div>
                        <div>
                            <div style="font-weight:600; font-size:16px;">\${this.config?.greeting || 'Hi there!'}</div>
                            <div style="font-size:14px; opacity:0.8;">\${block.tagline || ''}</div>
                        </div>
                    \`;
                    break;
                case 'ask_anything':
                    el.className = 'ask-anything-block';
                    el.innerHTML = \`<input type="text" placeholder="\${block.placeholder || 'Ask me anything...'}" readonly>\`;
                    el.addEventListener('click', () => {
                        this.openChatWithText('');
                    });
                    break;
                case 'announcement':
                    el.innerHTML = \`
                        <h4>\${block.title}</h4>
                        <p>\${block.body}</p>
                    \`;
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
                        c.innerHTML = \`
                            <h5>\${item.name}</h5>
                            <p>\${item.description ? item.description.substring(0,60) + '...' : ''}</p>
                        \`;
                        c.addEventListener('click', () => this.openChatWithText(\`Tell me more about \${item.name}\`));
                        scroll.appendChild(c);
                    }
                    el.appendChild(scroll);
                    break;
                case 'contact_actions':
                    const list = document.createElement('div');
                    list.className = 'contact-actions-list';
                    for (const act of (block.actions || [])) {
                        const a = document.createElement('a');
                        a.className = 'contact-btn';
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
                    el.innerHTML = \`<em>Unsupported block: \${block.type}</em>\`;
            }
            this.homeBlocksEl.appendChild(el);
        }
    }

    addMessage(msg) {
        this.messages.push(msg);
        const div = document.createElement('div');
        div.className = \`message \${msg.role}\`;
        div.textContent = msg.content;
        this.messagesEl.appendChild(div);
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
                    card.innerHTML = \`
                        <h4>\${item.name}</h4>
                        <p>\${item.description || ''}</p>
                        <div style="margin-top:4px; font-weight:bold; font-size:12px;">
                            \${item.price_min ? \`From \${item.currency} \${item.price_min}\` : 'Price on request'}
                        </div>
                    \`;
                    container.appendChild(card);
                }
                this.messagesEl.appendChild(container);
            } else if (block.type === 'contact_actions') {
                const container = document.createElement('div');
                container.className = 'rich-cards';
                for (const act of (block.actions || [])) {
                    const btn = document.createElement('a');
                    btn.className = 'chip';
                    btn.href = act.value || '#';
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
            const res = await fetch(`${this.apiBase}/v1/chat`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Widget-Public-Key': this.tenantKey,
                    'Authorization': \`Bearer \${this.sessionToken}\`
                },
                body: JSON.stringify({ message: text })
            });

            if (!res.ok) {
                console.error("Chat failed");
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
                const lines = chunk.split('\\n');
                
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
                                this.chatStatusEl.textContent = '';
                                this.addRichBlocks(data.blocks);
                            } else if (this.currentEvent === 'done') {
                                this.chatStatusEl.textContent = '';
                            }
                        } catch(e) { }
                    }
                }
            }
        } catch (e) {
            console.error("Stream error", e);
        }
    }
}

customElements.define('smart-agent-widget', SmartAgentWidget);

// Auto-inject
(function() {
    const scriptTag = document.currentScript;
    let tenant = 'wk_test';
    let api = 'http://localhost:8000';
    
    if (scriptTag) {
        tenant = scriptTag.getAttribute('data-tenant') || tenant;
        api = scriptTag.getAttribute('data-api') || api;
    }
    
    const widget = document.createElement('smart-agent-widget');
    widget.setAttribute('data-tenant', tenant);
    widget.setAttribute('data-api', api);
    document.body.appendChild(widget);
})();
