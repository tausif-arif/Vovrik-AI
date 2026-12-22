class SmartAgentWidget extends HTMLElement {
    constructor() {
        super();
        this.attachShadow({ mode: 'open' });
        this.isOpen = false;
        this.activeTab = 'home'; // 'home', 'chat'
        this.messages = [];
        this.sessionToken = null;
        this.homeBlocks = [];
        this.config = null;
        this.hasUnread = false;
        this.tenantKey = this.getAttribute('data-tenant') || 'wk_test';
        this.apiBase = this.getAttribute('data-api') || '';
    }

    async connectedCallback() {
        this.tenantKey = this.getAttribute('data-tenant') || this.tenantKey;
        this.apiBase = this.getAttribute('data-api') ?? this.apiBase;
        this.isEmbed = this.getAttribute('data-embed') === 'true';
        this.isOpen = this.isEmbed || this.getAttribute('data-open') === 'true';
        this.render();
        this.setupEventListeners();
        if (this.isOpen) {
            this.panelEl.classList.add('open');
            this.launcherEl.classList.add('is-open');
        }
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
                if (this.config?.branding?.primary_color) {
                    this._applyBrandTheme(this.config.branding.primary_color);
                }

                await this.fetchHomeBlocks();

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
                const errorText = await res.text();
                console.error("Failed to initialize session. Status:", res.status, "Response:", errorText);
                this.showHomeError("Unable to start widget session. Verify this domain is allowed in Settings.");
            }
        } catch (e) {
            console.error("Widget session error:", e);
            this.showHomeError("Unable to reach assistant service. Please try again.");
        }
    }

    showHomeError(message) {
        if (!this.homeBlocksEl) return;
        this.homeBlocksEl.innerHTML = `<div class="block" style="padding:20px;text-align:center;color:var(--text-mute);font-size:13px;">${this.escapeHtml(message)}</div>`;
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
                    --primary: ${this.config?.branding?.primary_color || '#2563EB'};
                    --primary-glow: ${this.config?.branding?.primary_color || '#3B82F6'};
                    --bg-app: linear-gradient(155deg, #FFFFFF 0%, #F4F7FF 52%, #E8F0FE 100%);
                    --surface: rgba(255, 255, 255, 0.88);
                    --surface-hover: #EAF0FB;
                    --text-main: #0F172A;
                    --text-mute: #64748B;
                    --border-light: rgba(37, 99, 235, 0.08);
                    --border-dark: rgba(15, 23, 42, 0.1);
                    --chip-bg: #EEF2FF;
                    --chip-color: #1D4ED8;
                    --wa-bg: #25D366;
                    --wa-hover: #1EAF55;
                    --phone-bg: #4F7EFF;
                    --phone-hover: #3A65E0;
                    
                    --shadow-xs: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
                    --shadow-sm: 0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1);
                    --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.08), 0 2px 4px -2px rgba(0, 0, 0, 0.04);
                    --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.08), 0 4px 6px -4px rgba(0, 0, 0, 0.04);
                    --shadow-xl: 0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1);
                    --shadow-float: 0 0 0 1px rgba(0,0,0,0.05), 0 12px 24px -4px rgba(0,0,0,0.1);
                    
                    --radius-sm: 8px;
                    --radius-md: 12px;
                    --radius-lg: 16px;
                    --radius-xl: 24px;
                    --radius-full: 9999px;
                    
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                    -webkit-font-smoothing: antialiased;
                    -moz-osx-font-smoothing: grayscale;
                    line-height: 1.5;
                }

                *, *::before, *::after {
                    box-sizing: border-box;
                }

                /* Scrollbar */
                ::-webkit-scrollbar { width: 4px; height: 4px; }
                ::-webkit-scrollbar-track { background: transparent; }
                ::-webkit-scrollbar-thumb { background: #E4E4E7; border-radius: var(--radius-full); }
                ::-webkit-scrollbar-thumb:hover { background: #D4D4D8; }

                /* Container & Launcher */
                .widget-container {
                    position: ${this.isEmbed ? 'relative' : (this.getAttribute('data-inline') === 'true' ? 'absolute' : 'fixed')};
                    ${this.isEmbed ? 'inset: auto; width: 100%; height: 100%; justify-content: center; align-items: center;' : 'bottom: 24px; right: 24px; align-items: flex-end;'}
                    z-index: ${this.isEmbed ? '1' : (this.getAttribute('data-inline') === 'true' ? '50' : '999999')};
                    display: flex;
                    flex-direction: column;
                }

                .launcher {
                    width: 56px;
                    height: 56px;
                    border-radius: var(--radius-full);
                    background: var(--primary);
                    color: var(--surface);
                    display: ${this.isEmbed ? 'none' : 'flex'};
                    align-items: center;
                    justify-content: center;
                    cursor: pointer;
                    box-shadow: var(--shadow-float);
                    transition: transform 0.3s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.3s ease;
                    border: none;
                    outline: none;
                }
                
                .launcher:hover {
                    transform: scale(1.05);
                    box-shadow: 0 0 0 1px rgba(0,0,0,0.05), 0 16px 32px -4px rgba(0,0,0,0.15);
                }
                
                .launcher:active {
                    transform: scale(0.95);
                }

                .launcher svg {
                    width: 24px;
                    height: 24px;
                    fill: none;
                    stroke: currentColor;
                    transition: transform 0.3s ease, opacity 0.3s ease;
                }
                
                .launcher.is-open svg.icon-chat { opacity: 0; transform: scale(0.5) rotate(-45deg); position: absolute; }
                .launcher.is-open svg.icon-close { opacity: 1; transform: scale(1) rotate(0deg); }
                .launcher:not(.is-open) svg.icon-close { opacity: 0; transform: scale(0.5) rotate(45deg); position: absolute; }
                .launcher:not(.is-open) svg.icon-chat { opacity: 1; transform: scale(1) rotate(0deg); }

                /* Main Panel */
                .panel {
                    display: none;
                    width: ${this.isEmbed ? '100%' : '420px'};
                    max-width: ${this.isEmbed ? '440px' : '420px'};
                    height: ${this.isEmbed ? 'min(680px, calc(100vh - 64px))' : '700px'};
                    max-height: calc(100vh - 100px);
                    background: var(--bg-app);
                    backdrop-filter: blur(24px) saturate(160%);
                    -webkit-backdrop-filter: blur(24px) saturate(160%);
                    border-radius: var(--radius-xl);
                    box-shadow: 0 0 0 1px rgba(255,255,255,0.4) inset, var(--shadow-float);
                    margin-bottom: ${this.isEmbed ? '0' : '20px'};
                    flex-direction: column;
                    overflow: hidden;
                    color: var(--text-main);
                    animation: slideUp 0.4s cubic-bezier(0.16, 1, 0.3, 1) forwards;
                    transform-origin: bottom right;
                    border: 1px solid rgba(0,0,0,0.08);
                }
                
                .panel::before {
                    content: '';
                    position: absolute;
                    top: -50px;
                    left: -50px;
                    width: 220px;
                    height: 220px;
                    background: var(--primary-glow, var(--primary));
                    opacity: 0.16;
                    filter: blur(44px);
                    z-index: 0;
                    border-radius: 50%;
                    pointer-events: none;
                }
                .panel::after {
                    content: '';
                    position: absolute;
                    bottom: 80px;
                    right: -50px;
                    width: 200px;
                    height: 200px;
                    background: #60A5FA;
                    opacity: 0.14;
                    filter: blur(44px);
                    z-index: 0;
                    border-radius: 50%;
                    pointer-events: none;
                }
                
                .panel.open {
                    display: flex;
                }

                @keyframes slideUp {
                    from { opacity: 0; transform: scale(0.95) translateY(20px); }
                    to { opacity: 1; transform: scale(1) translateY(0); }
                }

                /* Header */
                .header {
                    background: rgba(248, 250, 255, 0.72);
                    backdrop-filter: blur(14px);
                    -webkit-backdrop-filter: blur(14px);
                    padding: 24px 24px 16px;
                    display: flex;
                    flex-direction: column;
                    position: relative;
                    z-index: 10;
                    border-bottom: 1px solid var(--border-light);
                    flex-shrink: 0;
                }
                
                .header-top {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    margin-bottom: 16px;
                }

                .header-info {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                }

                .header-avatar {
                    width: 40px;
                    height: 40px;
                    border-radius: var(--radius-full);
                    background: var(--primary);
                    color: var(--surface);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 16px;
                    font-weight: 600;
                    box-shadow: var(--shadow-sm);
                }

                .header-text {
                    display: flex;
                    flex-direction: column;
                }

                .header-title {
                    font-weight: 600;
                    font-size: 16px;
                    color: var(--text-main);
                }

                .header-status {
                    display: flex;
                    align-items: center;
                    gap: 6px;
                    font-size: 12px;
                    color: var(--text-mute);
                }
                
                .status-dot {
                    width: 6px;
                    height: 6px;
                    background: #10B981;
                    border-radius: var(--radius-full);
                }

                .icon-btn {
                    background: transparent;
                    border: none;
                    color: var(--text-mute);
                    cursor: pointer;
                    width: 32px;
                    height: 32px;
                    border-radius: var(--radius-md);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    transition: all 0.2s;
                }
                .icon-btn:hover {
                    background: var(--surface-hover);
                    color: var(--text-main);
                }

                /* Segmented Control (Tabs) */
                .tab-bar {
                    display: flex;
                    background: rgba(244, 247, 255, 0.85);
                    backdrop-filter: blur(16px);
                    -webkit-backdrop-filter: blur(16px);
                    padding: 10px 24px max(10px, env(safe-area-inset-bottom));
                    border-top: 1px solid var(--border-light);
                    position: relative;
                    z-index: 20;
                    justify-content: space-around;
                    flex-shrink: 0;
                }
                
                .tab-btn {
                    flex: none;
                    padding: 4px 12px;
                    background: transparent;
                    border: none;
                    font-size: 11px;
                    font-weight: 500;
                    color: var(--text-mute);
                    cursor: pointer;
                    transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1);
                    position: relative;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    gap: 4px;
                }
                
                .tab-btn svg {
                    opacity: 0.7;
                    transition: all 0.2s;
                }
                
                .tab-btn:hover {
                    color: var(--text-main);
                }
                .tab-btn:hover svg {
                    opacity: 1;
                }
                
                .tab-btn.active {
                    color: var(--primary);
                    font-weight: 600;
                }
                .tab-btn.active svg {
                    opacity: 1;
                    stroke-width: 2.5;
                }
                
                .unread-badge {
                    display: none;
                    position: absolute;
                    top: 6px;
                    right: 18px;
                    width: 8px;
                    height: 8px;
                    background: #EF4444;
                    border-radius: var(--radius-full);
                }
                
                .unread-badge.show {
                    display: block;
                }

                /* Views */
                .view {
                    display: none;
                    flex: 1;
                    overflow-y: auto;
                    flex-direction: column;
                    z-index: 10;
                    position: relative;
                }
                .view.active {
                    display: flex;
                    animation: fadeIn 0.3s ease;
                }

                @keyframes fadeIn {
                    from { opacity: 0; }
                    to { opacity: 1; }
                }

                /* Home View Blocks */
                .blocks-container {
                    padding: 24px;
                    display: flex;
                    flex-direction: column;
                    gap: 24px;
                }

                /* Base Block */
                .block {
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                }

                .block-title {
                    font-size: 14px;
                    font-weight: 600;
                    color: var(--text-main);
                    margin: 0;
                }

                /* Hero Block */
                .block-hero {
                    align-items: flex-start;
                    text-align: left;
                    padding: 8px 0;
                    gap: 8px;
                }
                .hero-text {
                    background: rgba(255, 255, 255, 0.4);
                    border-radius: var(--radius-lg);
                    padding: 16px;
                    border: 1px solid rgba(255,255,255,0.5);
                    box-shadow: 0 2px 10px rgba(0,0,0,0.02);
                }
                .hero-text h2 {
                    margin: 0 0 8px 0;
                    font-size: 18px;
                    font-weight: 600;
                    color: var(--text-main);
                    letter-spacing: -0.01em;
                }
                .hero-text p {
                    margin: 0;
                    font-size: 15px;
                    color: var(--text-mute);
                    line-height: 1.5;
                }

                /* Ask Anything */
                .block-ask-anything {
                    display: flex;
                    align-items: center;
                    gap: 10px;
                    background: #F4F5F7;
                    border: 1px solid var(--border-light);
                    padding: 10px 14px;
                    border-radius: var(--radius-xl);
                    cursor: text;
                    box-shadow: none;
                    transition: all 0.2s;
                }
                .block-ask-anything:hover {
                    background: var(--surface-hover);
                    transform: translateY(-1px);
                }
                .ask-icon { color: var(--text-mute); }
                .ask-placeholder { flex: 1; color: var(--text-mute); font-size: 15px; }
                .ask-kbd {
                    background: rgba(255,255,255,0.5);
                    border-radius: 6px;
                    padding: 4px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    color: var(--text-mute);
                }

                /* Quick Actions */
                .quick-actions-grid {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 10px;
                }
                .quick-action-btn {
                    background: rgba(0, 0, 0, 0.05);
                    border: none;
                    border-radius: var(--radius-full);
                    padding: 8px 18px;
                    font-size: 13px;
                    font-weight: 500;
                    cursor: pointer;
                    color: var(--text-main);
                    transition: all 0.2s;
                    box-shadow: none;
                }
                .quick-action-btn:hover {
                    background: rgba(0, 0, 0, 0.08);
                    color: var(--text-main);
                    transform: translateY(-1px);
                    box-shadow: none;
                }

                /* Announcement */
                .block-announcement {
                    background: var(--surface);
                    border-radius: var(--radius-lg);
                    padding: 16px;
                    box-shadow: var(--shadow-sm);
                }
                .block-announcement h4 {
                    margin: 0 0 6px 0;
                    color: var(--text-main);
                    font-weight: 600;
                    font-size: 15px;
                }
                .block-announcement p {
                    margin: 0;
                    font-size: 14px;
                    color: var(--text-mute);
                    line-height: 1.5;
                }

                /* Featured Products & Services (Offerings) */
                .featured-cards,
                .featured-offerings {
                    display: flex;
                    overflow-x: auto;
                    gap: 12px;
                    padding-bottom: 8px;
                    scroll-snap-type: x mandatory;
                    margin: 0 -8px;
                    padding-left: 8px;
                    padding-right: 8px;
                    scrollbar-width: none;
                    -ms-overflow-style: none;
                }
                .featured-cards::-webkit-scrollbar,
                .featured-offerings::-webkit-scrollbar {
                    display: none;
                }
                .featured-card,
                .featured-offering-card {
                    min-width: 240px;
                    width: 240px;
                    scroll-snap-align: start;
                    border: 1px solid var(--border-light);
                    border-radius: var(--radius-lg);
                    background: #F4F5F7;
                    cursor: pointer;
                    transition: all 0.2s;
                    box-shadow: none;
                    display: flex;
                    flex-direction: column;
                    overflow: hidden;
                }
                .featured-card:hover,
                .featured-offering-card:hover {
                    background: var(--surface-hover);
                    transform: translateY(-2px);
                    box-shadow: none;
                }
                .featured-card img,
                .featured-offering-card img { width: 100%; height: 130px; object-fit: cover; }
                .featured-card-content,
                .featured-offering-content { padding: 12px 16px 16px; display: flex; flex-direction: column; gap: 4px; }
                .featured-card h5,
                .featured-offering-card h5 { margin: 0; font-size: 14px; font-weight: 600; color: var(--text-main); }
                .featured-card p,
                .featured-offering-card p { margin: 0; font-size: 13px; color: var(--text-mute); line-height: 1.5; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
                .offering-badge {
                    align-self: flex-start;
                    font-size: 9px;
                    font-weight: 700;
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                    background: rgba(79, 126, 255, 0.12);
                    color: var(--primary);
                    padding: 2px 6px;
                    border-radius: 4px;
                    margin-bottom: 2px;
                }

                /* Action / Contact Lists */
                .action-list {
                    display: flex;
                    flex-direction: column;
                    gap: 8px;
                }
                .action-card {
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    padding: 14px 16px;
                    background: #F4F5F7;
                    border: 1px solid var(--border-light);
                    border-radius: var(--radius-lg);
                    cursor: pointer;
                    text-decoration: none;
                    color: var(--text-main);
                    transition: all 0.2s;
                    box-shadow: none;
                }
                .action-card:hover {
                    background: var(--surface-hover);
                    transform: translateY(-1px);
                    box-shadow: none;
                }
                /* WhatsApp - Premium Gradient */
                .action-card.contact-whatsapp {
                    background: linear-gradient(135deg, #25D366 0%, #1DA851 100%);
                    color: #FFFFFF;
                    box-shadow: 0 4px 12px rgba(37,211,102,0.15);
                    border: none;
                }
                .action-card.contact-whatsapp:hover { 
                    background: linear-gradient(135deg, #1DA851 0%, #15853D 100%);
                    box-shadow: 0 6px 16px rgba(37,211,102,0.25); 
                }
                .action-card.contact-whatsapp .action-card-subtitle { color: rgba(255,255,255,0.85); }
                .action-card.contact-whatsapp .action-icon { color: #FFFFFF; }
                
                /* Phone - Premium Gradient */
                .action-card.contact-phone {
                    background: linear-gradient(135deg, #4F7EFF 0%, #355CC9 100%);
                    color: #FFFFFF;
                    box-shadow: 0 4px 12px rgba(79,126,255,0.15);
                    border: none;
                }
                .action-card.contact-phone:hover { 
                    background: linear-gradient(135deg, #355CC9 0%, #2544A3 100%);
                    box-shadow: 0 6px 16px rgba(79,126,255,0.25); 
                }
                .action-card.contact-phone .action-card-subtitle { color: rgba(255,255,255,0.85); }
                .action-card.contact-phone .action-icon { color: #FFFFFF; }
                .action-card-content {
                    display: flex;
                    flex-direction: column;
                    gap: 2px;
                }
                .action-card-title {
                    font-size: 14px;
                    font-weight: 600;
                }
                .action-card-subtitle {
                    font-size: 12px;
                    color: var(--text-mute);
                }
                .action-icon {
                    color: var(--text-mute);
                }

                /* Chat View */
                .chat-view {
                    position: relative;
                }
                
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

                .message-content {
                    display: flex;
                    gap: 12px;
                    max-width: 85%;
                }

                .message-wrapper.user .message-content {
                    flex-direction: row-reverse;
                }

                .msg-avatar {
                    width: 28px;
                    height: 28px;
                    border-radius: var(--radius-full);
                    background: var(--primary);
                    color: var(--surface);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 12px;
                    font-weight: 600;
                    flex-shrink: 0;
                    margin-top: 4px;
                }

                .message {
                    padding: 12px 16px;
                    border-radius: var(--radius-xl);
                    font-size: 15px;
                    line-height: 1.5;
                    box-shadow: none;
                }
                
                .message.user {
                    background: var(--primary);
                    color: var(--surface);
                    border-bottom-right-radius: 4px;
                }
                
                .message.assistant {
                    background: rgba(0, 0, 0, 0.06);
                    color: var(--text-main);
                    border-bottom-left-radius: 4px;
                    box-shadow: none;
                }

                .user-offering-preview,
                .user-product-preview {
                    display: flex;
                    flex-direction: row;
                    align-items: center;
                    gap: 8px;
                    background: rgba(255, 255, 255, 0.16);
                    border-radius: var(--radius-md);
                    overflow: hidden;
                    margin-bottom: 6px;
                    padding: 6px 8px;
                    border: 1px solid rgba(255, 255, 255, 0.25);
                    text-align: left;
                    max-width: 240px;
                }
                .user-offering-thumb,
                .user-product-thumb {
                    width: 56px;
                    height: 42px;
                    min-width: 56px;
                    border-radius: 6px;
                    object-fit: contain;
                    background: rgba(255, 255, 255, 0.92);
                }
                .user-offering-info,
                .user-product-info {
                    padding: 0;
                    min-width: 0;
                }
                .user-offering-badge,
                .user-product-badge {
                    display: inline-block;
                    font-size: 9px;
                    font-weight: 700;
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                    background: rgba(255, 255, 255, 0.25);
                    padding: 2px 6px;
                    border-radius: 4px;
                    margin-bottom: 4px;
                }
                .user-offering-title,
                .user-product-title {
                    font-size: 13px;
                    font-weight: 600;
                    color: #ffffff;
                    line-height: 1.3;
                }
                .user-offering-desc,
                .user-product-desc {
                    font-size: 11px;
                    color: rgba(255, 255, 255, 0.9);
                    line-height: 1.4;
                    margin-top: 3px;
                    display: -webkit-box;
                    -webkit-line-clamp: 2;
                    -webkit-box-orient: vertical;
                    overflow: hidden;
                }
                .contact-chips-row {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 8px;
                    margin-top: 8px;
                    margin-left: 40px;
                }
                .contact-chip-btn {
                    display: inline-flex;
                    align-items: center;
                    gap: 6px;
                    padding: 7px 14px;
                    background: var(--surface);
                    border: 1px solid var(--border-light);
                    border-radius: var(--radius-full, 9999px);
                    font-size: 12px;
                    font-weight: 500;
                    color: var(--text-main);
                    text-decoration: none;
                    transition: all 0.15s;
                    box-shadow: 0 1px 2px rgba(0,0,0,0.05);
                }
                .contact-chip-btn:hover {
                    background: var(--surface-hover);
                    border-color: var(--primary);
                    transform: translateY(-1px);
                }

                /* Rich Response Offerings / Products / Services Blocks in Chat */
                .rich-offerings,
                .rich-cards {
                    display: flex;
                    flex-direction: column;
                    gap: 6px;
                    margin-top: 6px;
                    width: calc(100% - 40px);
                    max-width: calc(100% - 40px);
                    margin-left: 40px; /* Aligned with message text */
                }
                .rich-offering-item,
                .rich-card {
                    display: flex;
                    flex-direction: row;
                    align-items: flex-start;
                    gap: 10px;
                    background: var(--surface);
                    border: 1px solid var(--border-light);
                    border-radius: var(--radius-md, 10px);
                    padding: 8px 10px;
                    box-shadow: var(--shadow-sm);
                    overflow: hidden;
                    cursor: pointer;
                    transition: all 0.2s;
                }
                .rich-offering-item:hover,
                .rich-card:hover {
                    background: var(--surface-hover);
                    border-color: var(--primary);
                    transform: translateY(-1px);
                }
                .rich-offering-item img,
                .rich-card img {
                    width: 72px;
                    height: 52px;
                    min-width: 72px;
                    object-fit: contain;
                    background: #f8fafc;
                    border: 1px solid rgba(0, 0, 0, 0.06);
                    border-radius: var(--radius-sm, 6px);
                    padding: 2px;
                    margin: 0;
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
                .offering-type-tag {
                    display: inline-block;
                    align-self: flex-start;
                    font-size: 9px;
                    font-weight: 700;
                    text-transform: uppercase;
                    letter-spacing: 0.4px;
                    background: rgba(79, 126, 255, 0.12);
                    color: var(--primary);
                    padding: 1px 5px;
                    border-radius: 4px;
                    margin-bottom: 1px;
                }
                .rich-offering-item h4,
                .rich-card h4 { margin: 0; font-size: 13px; font-weight: 600; line-height: 1.3; color: var(--text-main); }
                .rich-offering-item p,
                .rich-card p {
                    margin: 0;
                    font-size: 12px;
                    line-height: 1.35;
                    color: var(--text-mute);
                    display: -webkit-box;
                    -webkit-line-clamp: 2;
                    -webkit-box-orient: vertical;
                    overflow: hidden;
                }
                .rich-offering-price,
                .rich-card-price { margin-top: 2px; font-size: 11px; font-weight: 600; color: var(--primary); }

                /* Chat Chips */
                .chips {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 8px;
                    padding: 0 24px 4px;
                }
                .chip {
                    background: rgba(0, 0, 0, 0.05);
                    border: none;
                    border-radius: var(--radius-full);
                    padding: 7px 16px;
                    font-size: 13px;
                    font-weight: 500;
                    cursor: pointer;
                    color: var(--text-main);
                    transition: all 0.2s;
                    box-shadow: none;
                }
                .chip:hover {
                    background: rgba(0, 0, 0, 0.08);
                    color: var(--text-main);
                    transform: translateY(-1px);
                    box-shadow: none;
                }
                .chip.used {
                    opacity: 0.4;
                    pointer-events: none;
                    background: var(--bg-app);
                    color: var(--text-mute);
                    box-shadow: none;
                }
                
                .status {
                    font-size: 12px;
                    color: var(--text-mute);
                    text-align: center;
                    padding-bottom: 8px;
                    height: 20px;
                }

                /* Typing Indicator */
                .typing-indicator {
                    display: flex;
                    align-items: center;
                    gap: 4px;
                    padding: 16px 18px;
                    background: var(--surface);
                    border-radius: var(--radius-xl);
                    border-bottom-left-radius: 4px;
                    box-shadow: var(--shadow-sm);
                }
                .typing-dot {
                    width: 6px;
                    height: 6px;
                    background: var(--text-mute);
                    border-radius: var(--radius-full);
                    animation: typingPulse 1.4s infinite ease-in-out both;
                }
                .typing-dot:nth-child(1) { animation-delay: -0.32s; }
                .typing-dot:nth-child(2) { animation-delay: -0.16s; }
                @keyframes typingPulse {
                    0%, 80%, 100% { transform: scale(0); opacity: 0.4; }
                    40% { transform: scale(1); opacity: 1; }
                }

                /* Input Area */
                .chat-footer {
                    background: transparent;
                    padding: 4px 24px 16px;
                    position: sticky;
                    bottom: 0;
                    z-index: 10;
                }
                .input-area {
                    display: flex;
                    gap: 12px;
                    align-items: center;
                }
                .input-area input {
                    flex: 1;
                    padding: 12px 16px;
                    background: var(--surface);
                    border: none;
                    color: var(--text-main);
                    border-radius: var(--radius-full);
                    outline: none;
                    font-size: 15px;
                    transition: all 0.2s;
                    box-shadow: var(--shadow-sm);
                }
                .input-area input:focus {
                    box-shadow: 0 0 0 3px rgba(79, 126, 255, 0.15), var(--shadow-sm);
                }
                .input-area input::placeholder {
                    color: var(--text-mute);
                }
                .input-area button {
                    background: var(--primary);
                    color: var(--surface);
                    border: none;
                    border-radius: var(--radius-full);
                    width: 44px;
                    height: 44px;
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    transition: all 0.2s;
                    box-shadow: var(--shadow-md);
                    flex-shrink: 0;
                }
                .input-area button:hover:not(:disabled) {
                    transform: translateY(-1px);
                    box-shadow: var(--shadow-lg);
                }
                .input-area button:disabled {
                    background: var(--border-dark);
                    cursor: not-allowed;
                    box-shadow: none;
                }
                .input-area button svg {
                    width: 18px;
                    height: 18px;
                    fill: none;
                    stroke: currentColor;
                    stroke-width: 2;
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
                        border: none;
                    }
                    .header {
                        padding: 20px 20px 16px;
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
                    .blocks-container {
                        padding: 20px;
                    }
                    .messages {
                        padding: 20px;
                    }
                    .input-area {
                        padding: 0 20px 20px;
                    }
                }
            </style>
            
            <div class="widget-container">
                <div class="panel" id="panel">
                    <div class="header">
                        <div class="header-top">
                            <div class="header-info">
                                <div class="header-avatar" id="headerAvatar">AI</div>
                                <div class="header-text">
                                    <div class="header-title" id="headerTitle">Welcome</div>
                                    <div class="header-status">
                                        <span class="status-dot"></span>
                                        <span id="headerSubtitle">AI guide · replies instantly</span>
                                    </div>
                                </div>
                            </div>
                            <button class="icon-btn close-btn" aria-label="Close">
                                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
                            </button>
                        </div>
                    </div>
                    
                    <div class="view home-view active" id="homeView">
                        <div class="blocks-container" id="homeBlocks">
                            <!-- Skeleton loader -->
                            <div class="block" style="display:flex; flex-direction:column; gap:12px; opacity:0.5; align-items:center; padding: 40px 0;">
                                <div style="width:64px; height:64px; border-radius:50%; background:var(--border-light);"></div>
                                <div style="width:120px; height:20px; background:var(--border-light); border-radius:4px;"></div>
                                <div style="width:200px; height:16px; background:var(--border-light); border-radius:4px;"></div>
                            </div>
                        </div>
                    </div>

                    <div class="view chat-view" id="chatView">
                        <div class="messages" id="messages"></div>
                        <div class="chat-footer">
                            <div class="chips" id="chatChips"></div>
                            <div class="status" id="chatStatus"></div>
                            <form class="input-area" id="chatForm">
                                <input type="text" id="chatInput" placeholder="Write a message..." autocomplete="off" aria-label="Message text">
                                <button type="submit" id="sendBtn" aria-label="Send" disabled>
                                    <svg viewBox="0 0 24 24"><path d="M22 2 11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>
                                </button>
                            </form>
                        </div>
                    </div>

                    <div class="tab-bar">
                        <button class="tab-btn active" data-tab="home" aria-label="Home Tab">
                            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/></svg>
                            Home
                        </button>
                        <button class="tab-btn" data-tab="chat" aria-label="Chat Tab">
                            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z"/></svg>
                            Messages
                            <div class="unread-badge" id="unreadBadge"></div>
                        </button>
                    </div>
                </div>
                
                <button class="launcher" id="launcher" aria-label="Open chat">
                    <svg class="icon-chat" viewBox="0 0 24 24" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m3 21 1.9-5.7a8.5 8.5 0 1 1 3.8 3.8z"/></svg>
                    <svg class="icon-close" viewBox="0 0 24 24" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6L6 18M6 6l12 12"/></svg>
                </button>
            </div>
        `;

        this.panelEl = this.shadowRoot.getElementById('panel');
        this.launcherEl = this.shadowRoot.getElementById('launcher');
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
        this.launcherEl.addEventListener('click', () => {
            this.isOpen = !this.isOpen;
            this.panelEl.classList.toggle('open', this.isOpen);
            this.launcherEl.classList.toggle('is-open', this.isOpen);
            if (this.isOpen && this.activeTab === 'chat') {
                this.chatInput.focus();
                this.hasUnread = false;
                this.updateTabBar();
            }
        });

        this.shadowRoot.querySelector('.close-btn').addEventListener('click', () => {
            if (this.isEmbed) {
                this.dispatchEvent(new CustomEvent('smart-agent-close', { bubbles: true, composed: true }));
                return;
            }
            this.isOpen = false;
            this.panelEl.classList.remove('open');
            this.launcherEl.classList.remove('is-open');
        });

        const tabs = this.shadowRoot.querySelectorAll('.tab-btn');
        tabs.forEach(tab => {
            tab.addEventListener('click', () => {
                const target = tab.getAttribute('data-tab');
                this.switchTab(target);
            });
        });

        this.chatInput.addEventListener('input', () => {
            this.sendBtn.disabled = this.chatInput.value.trim().length === 0;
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
            this.sendBtn.disabled = true;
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
            this.launcherEl.classList.add('is-open');
        }

        this.chatInput.value = text;
        this.sendBtn.disabled = text.trim().length === 0;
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

    _applyBrandTheme(rawColor) {
        if (!rawColor || typeof rawColor !== 'string') return;
        const hex = rawColor.trim();
        const m = /^#([0-9a-fA-F]{6})$/.exec(hex);
        if (!m) return;
        const val = m[1];
        const r = parseInt(val.slice(0, 2), 16);
        const g = parseInt(val.slice(2, 4), 16);
        const b = parseInt(val.slice(4, 6), 16);
        this.style.setProperty('--primary', hex);
        this.style.setProperty('--primary-glow', hex);

        // Near-neutral dark defaults keep the crisp white-bluish glass gradient
        const spread = Math.max(r, g, b) - Math.min(r, g, b);
        if (spread >= 18) {
            this.style.setProperty(
                '--bg-app',
                `linear-gradient(155deg, #FAFCFF 0%, rgba(${r}, ${g}, ${b}, 0.06) 54%, rgba(${r}, ${g}, ${b}, 0.13) 100%), linear-gradient(155deg, #FFFFFF 0%, #F2F6FF 100%)`
            );
        } else {
            this.style.setProperty(
                '--bg-app',
                'linear-gradient(155deg, #FFFFFF 0%, #F4F7FF 52%, #E8F0FE 100%)'
            );
        }
    }

    renderHomeBlocks() {
        if (this.config && this.config.branding && this.config.branding.primary_color) {
            this._applyBrandTheme(this.config.branding.primary_color);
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
                    const name = this.config?.branding?.persona_name || 'there';
                    el.innerHTML = `
                        <div class="hero-text">
                            <h2>Hi ${name} 👋</h2>
                            <p>${this.config?.greeting || 'How can I help you today?'}</p>
                            ${block.tagline ? `<p style="margin-top: 8px; font-size: 13px; opacity: 0.8;">${block.tagline}</p>` : ''}
                        </div>
                    `;
                    break;
                case 'ask_anything':
                    el.className = 'block-ask-anything';
                    el.innerHTML = `
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="ask-icon"><circle cx="11" cy="11" r="8"></circle><path d="m21 21-4.3-4.3"></path></svg>
                        <span class="ask-placeholder">${block.placeholder || 'Ask me anything...'}</span>
                        <div class="ask-kbd">
                            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m5 12 7-7 7 7"/><path d="M12 19V5"/></svg>
                        </div>
                    `;
                    el.addEventListener('click', () => {
                        this.openChatWithText('');
                    });
                    break;
                case 'announcement':
                    el.className = 'block block-announcement';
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
                        });
                        grid.appendChild(btn);
                    }
                    el.appendChild(grid);
                    break;
                case 'featured_items':
                    const blockTitle = block.title || 'Featured Products & Services';
                    el.innerHTML = `<h4 class="block-title">${blockTitle}</h4>`;
                    const scroll = document.createElement('div');
                    scroll.className = 'featured-offerings';
                    for (const item of (block.items || [])) {
                        const c = document.createElement('div');
                        c.className = 'featured-offering-card';
                        const cImgSrc = item.image || item.image_url || '';
                        const cImg = cImgSrc ? `<img src="${cImgSrc}" alt="${(item.name || '').replace(/"/g, '&quot;')}" loading="lazy" onerror="this.remove()" />` : '';
                        const category = (item.entity_type || item.type || 'Product');
                        const priceHtml = item.price_min ? `<div style="margin-top: 4px; font-size: 12px; font-weight: 600; color: var(--primary);">From ${(item.currency || '₹')} ${item.price_min}</div>` : '';
                        c.innerHTML = `
                            ${cImg}
                            <div class="featured-offering-content">
                                <span class="offering-badge">${category.toUpperCase()}</span>
                                <h5>${item.name || ''}</h5>
                                <p>${item.description || ''}</p>
                                ${priceHtml}
                            </div>
                        `;
                        c.addEventListener('click', () => {
                            this._askAboutOffering(item);
                        });
                        scroll.appendChild(c);
                    }
                    el.appendChild(scroll);
                    break;
                case 'contact_actions':
                    const contactList = document.createElement('div');
                    contactList.className = 'action-list';
                    if (block.title) {
                        el.innerHTML = `<h4 class="block-title">${block.title}</h4>`;
                    }
                    for (const act of (block.actions || [])) {
                        const a = document.createElement('a');
                        const kind = (act.kind || '').toLowerCase();
                        let contactClass = 'action-card';
                        let contactIcon = `<svg class="action-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>`;

                        if (kind === 'whatsapp') {
                            contactClass = 'action-card contact-whatsapp';
                            contactIcon = `<svg class="action-icon" width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51a12.8 12.8 0 0 0-.57-.01c-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 0 1-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 0 1-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 0 1 2.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0 0 12.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 0 0 5.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 0 0-3.48-8.413z"/></svg>`;
                        } else if (kind === 'phone' || kind === 'call') {
                            contactClass = 'action-card contact-phone';
                            contactIcon = `<svg class="action-icon" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07A19.5 19.5 0 0 1 4.69 12 19.79 19.79 0 0 1 1.61 3.5 2 2 0 0 1 3.59 1h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L7.91 8.6a16 16 0 0 0 6.5 6.5l.96-.96a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>`;
                        }

                        a.className = contactClass;
                        a.href = act.url || '#';
                        a.target = '_blank';

                        const sub = act.subtitle ? `<span class="action-card-subtitle">${act.subtitle}</span>` : '';
                        a.innerHTML = '<div class="action-card-content"><span class="action-card-title">' + act.label + '</span>' + sub + '</div>' + contactIcon;

                        contactList.appendChild(a);
                    }
                    el.appendChild(contactList);
                    break;
                case 'resume_conversation':
                    el.innerHTML = `
                        <div class="action-card">
                            <div class="action-card-content">
                                <span class="action-card-title">${block.title || 'Resume Conversation'}</span>
                                <span class="action-card-subtitle">${block.subtitle || 'Pick up where you left off'}</span>
                            </div>
                            <svg class="action-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
                        </div>
                    `;
                    el.addEventListener('click', () => {
                        this.switchTab('chat');
                        if (!this.isOpen) {
                            this.isOpen = true;
                            this.panelEl.classList.add('open');
                            this.launcherEl.classList.add('is-open');
                        }
                    });
                    break;
                case 'info_status':
                    el.innerHTML = `
                        <div style="background: var(--surface); padding: 16px; border-radius: var(--radius-lg); border: 1px solid var(--border-light);">
                            <h4 style="margin:0 0 4px 0; font-size:14px; font-weight:600; color:var(--text-main);">${block.title || ''}</h4>
                            <p style="margin:0; font-size:13px; color:var(--text-mute);">${block.body || ''}</p>
                        </div>
                    `;
                    break;
                case 'link_cards':
                    if (block.title) {
                        el.innerHTML = `<h4 class="block-title">${block.title}</h4>`;
                    }
                    const linksList = document.createElement('div');
                    linksList.className = 'action-list';
                    for (const link of (block.links || [])) {
                        const a = document.createElement('a');
                        a.className = 'action-card';
                        a.href = link.url || '#';
                        a.target = link.url ? '_blank' : '_self';
                        a.innerHTML = `
                            <div class="action-card-content">
                                <span class="action-card-title">${link.title}</span>
                                ${link.subtitle ? `<span class="action-card-subtitle">${link.subtitle}</span>` : ''}
                            </div>
                            <svg class="action-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>
                        `;
                        linksList.appendChild(a);
                    }
                    el.appendChild(linksList);
                    break;
                case 'faq_list':
                    if (block.title) {
                        el.innerHTML = `<h4 class="block-title">${block.title}</h4>`;
                    }
                    const faqList = document.createElement('div');
                    faqList.className = 'action-list';
                    for (const q of (block.questions || [])) {
                        const btn = document.createElement('button');
                        btn.className = 'action-card';
                        btn.style.textAlign = 'left';
                        btn.style.width = '100%';
                        btn.style.background = 'var(--surface)';
                        btn.style.border = '1px solid var(--border-light)';
                        btn.innerHTML = `
                            <div class="action-card-content">
                                <span class="action-card-title" style="font-weight: 500;">${q}</span>
                            </div>
                            <svg class="action-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 18 6-6-6-6"/></svg>
                        `;
                        btn.addEventListener('click', async () => {
                            this.openChatWithText(q);
                            this.chatInput.value = '';
                            this.addMessage({ role: 'user', content: q });
                            this.chatInput.disabled = true;
                            this.sendBtn.disabled = true;
                            await this.sendMessage(q);
                            this.chatInput.disabled = false;
                        });
                        faqList.appendChild(btn);
                    }
                    el.appendChild(faqList);
                    break;
                default:
                    el.innerHTML = `<em style="color:var(--text-mute); font-size:13px;">Unsupported block: ${block.type}</em>`;
            }
            this.homeBlocksEl.appendChild(el);
        }
    }

    showTyping() {
        if (this.typingIndicator) return;
        this.typingIndicator = document.createElement('div');
        this.typingIndicator.className = 'message-wrapper assistant';
        this.typingIndicator.innerHTML = `
            <div class="message-content">
                <div class="msg-avatar">${this.config?.branding?.avatar_initials || 'AI'}</div>
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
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

    escapeHtml(str) {
        return String(str ?? '')
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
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
        const wrapper = document.createElement('div');
        wrapper.className = `message-wrapper ${msg.role}`;

        let avatarHtml = '';
        if (msg.role === 'assistant') {
            avatarHtml = `<div class="msg-avatar">${this.escapeHtml(this.config?.branding?.avatar_initials || 'AI')}</div>`;
        }

        let offeringHtml = '';
        const offering = msg.offering || msg.product;
        if (offering) {
            const pType = offering.entity_type || 'Product';
            const pImgUrl = offering.image_url || offering.image || '';
            const pImg = pImgUrl ? `<img src="${this.escapeHtml(pImgUrl)}" class="user-offering-thumb" alt="${this.escapeHtml(offering.name || '')}" onerror="this.remove()" />` : '';
            const pDesc = offering.description ? `<div class="user-offering-desc">${this.escapeHtml(offering.description)}</div>` : '';
            offeringHtml = `
                <div class="user-offering-preview">
                    ${pImg}
                    <div class="user-offering-info">
                        <span class="user-offering-badge">${this.escapeHtml(pType.toUpperCase())}</span>
                        <div class="user-offering-title">${this.escapeHtml(offering.name || '')}</div>
                        ${pDesc}
                    </div>
                </div>
            `;
        }

        wrapper.innerHTML = `
            <div class="message-content">
                ${avatarHtml}
                <div class="message ${msg.role}">
                    ${offeringHtml}
                    <div class="message-text">${this.formatMessageHtml(msg.content)}</div>
                </div>
            </div>
        `;

        this.messagesEl.appendChild(wrapper);
        this.scrollToBottom();
        return wrapper.querySelector('.message');
    }

    addRichBlocks(blocks) {
        for (const block of blocks) {
            if (block.type === 'text' || block.type === 'summary_confirm') {
                this.addMessage({ role: 'assistant', content: block.content });
            } else if (block.type === 'chips') {
                this.addChips(block.options || []);
            } else if (block.type === 'stepper') {
                const container = document.createElement('div');
                container.className = 'chips';
                const input = document.createElement('input');
                input.type = 'number';
                input.min = String(block.min ?? 1);
                input.max = String(block.max ?? 30);
                input.value = String(block.default ?? block.min ?? 1);
                input.style.cssText = 'width:76px;padding:6px 8px;border:1px solid #d1d5db;border-radius:8px;margin-right:8px;';
                const submit = document.createElement('button');
                submit.className = 'chip';
                submit.textContent = 'Confirm';
                submit.addEventListener('click', async () => {
                    container.remove();
                    this.addMessage({ role: 'user', content: input.value });
                    await this.sendMessage(input.value);
                });
                container.appendChild(input);
                container.appendChild(submit);
                this.messagesEl.appendChild(container);
            } else if (block.type === 'date_range') {
                const container = document.createElement('div');
                container.className = 'chips';
                const input = document.createElement('input');
                input.type = 'date';
                input.style.cssText = 'padding:6px 8px;border:1px solid #d1d5db;border-radius:8px;margin-right:8px;';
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
                container.className = 'rich-offerings';
                for (const day of (block.days || [])) {
                    const itemEl = document.createElement('div');
                    itemEl.className = 'rich-offering-item';
                    itemEl.style.flexDirection = 'column';
                    itemEl.style.gap = '4px';
                    const lines = (day.items || []).map(it =>
                        '<div style="font-size:12px;margin:4px 0;"><strong>' + (it.time || '') + '</strong>: ' + (it.name || it.id || '') + (it.reason ? ' — ' + it.reason : '') + '</div>'
                    ).join('');
                    itemEl.innerHTML = '<h4>Day ' + (day.day || '') + ': ' + (day.title || '') + '</h4>' + lines;
                    container.appendChild(itemEl);
                }
                this.messagesEl.appendChild(container);
            } else if (block.type === 'offerings' || block.type === 'products' || block.type === 'services' || block.type === 'cards') {
                const container = document.createElement('div');
                container.className = 'rich-offerings';
                for (const item of (block.items || [])) {
                    const itemEl = document.createElement('div');
                    itemEl.className = 'rich-offering-item';
                    const category = (item.entity_type || item.type || 'Item');
                    const imgSrc = item.image || item.image_url || '';
                    const rImg = imgSrc ? `<img src="${this.escapeHtml(imgSrc)}" alt="${this.escapeHtml(item.name || '')}" loading="lazy" onerror="this.remove()" />` : '';
                    const rDesc = item.description ? `<p>${this.escapeHtml(item.description)}</p>` : '';
                    const locLabel = item.location && (item.location.landmark || item.location.address);
                    const rLoc = locLabel
                        ? `<div style="font-size:11px;opacity:0.75;margin-top:2px;">${this.escapeHtml(locLabel)}</div>`
                        : '';
                    const rPrice = item.price_min
                        ? `<div class="rich-offering-price">From ${this.escapeHtml(item.currency || '₹')} ${this.escapeHtml(String(item.price_min))}</div>`
                        : (item.attributes && item.attributes.show_price_on_request ? '<div class="rich-offering-price">Price on request</div>' : '');
                    const rawUrl = item.url || (item.contact && item.contact.website) || (item.attributes && (item.attributes.url || item.attributes.website)) || '';
                    const safeUrl = /^https?:\/\//i.test(String(rawUrl)) ? String(rawUrl) : '';
                    const rLink = safeUrl ? `<a class="offering-ext-link" href="${this.escapeHtml(safeUrl)}" target="_blank" rel="noopener noreferrer">Open link ↗</a>` : '';
                    itemEl.innerHTML = `${rImg}<div class="rich-offering-body"><span class="offering-type-tag">${this.escapeHtml(category.toUpperCase())}</span><h4>${this.escapeHtml(item.name || '')}</h4>${rDesc}${rLoc}${rPrice}${rLink}</div>`;
                    const extLink = itemEl.querySelector('.offering-ext-link');
                    if (extLink) {
                        extLink.addEventListener('click', (e) => e.stopPropagation());
                    }
                    itemEl.addEventListener('click', () => {
                        this._askAboutOffering(item);
                    });
                    container.appendChild(itemEl);
                }
                this.messagesEl.appendChild(container);
            } else if (block.type === 'contact_actions') {
                const container = document.createElement('div');
                container.className = 'contact-chips-row';
                for (const act of (block.actions || []).slice(0, 2)) {
                    const btn = document.createElement('a');
                    btn.className = 'contact-chip-btn';
                    btn.href = act.url || act.value || '#';
                    btn.target = '_blank';
                    btn.innerHTML = `<span class="contact-chip-label">${act.label}</span> ↗`;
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
            });
            this.chatChipsEl.appendChild(btn);
        }
    }

    scrollToBottom() {
        this.messagesEl.scrollTop = this.messagesEl.scrollHeight;
    }

    async submitFeedback(rating) {
        try {
            await fetch(`${this.apiBase}/v1/widget/feedback`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-Widget-Public-Key": this.tenantKey,
                    "Authorization": `Bearer ${this.sessionToken}`
                },
                body: JSON.stringify({
                    rating,
                    tags: [],
                    trigger: "manual",
                    trace_id: this.lastTraceId || undefined,
                })
            });
        } catch (e) {
            console.error("Failed to submit feedback", e);
        }
    }

    async sendMessage(text, offeringContext = null) {
        try {
            this.showTyping();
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
                this.hideTyping();
                return;
            }

            const reader = res.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let sseBuffer = '';
            let streamText = '';
            let streamEl = null;
            let blocksReceived = false;

            const removeStreamEl = () => {
                if (streamEl) {
                    const wrapper = streamEl.closest('.message-wrapper') || streamEl;
                    wrapper.remove();
                    streamEl = null;
                }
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
                                    const textTarget = streamEl.querySelector('.message-text') || streamEl;
                                    textTarget.innerHTML = this.formatMessageHtml(streamText);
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
        } finally {
            this.hideTyping();
        }
    }
}

customElements.define('smart-agent-widget', SmartAgentWidget);

// Auto-inject
(function () {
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
