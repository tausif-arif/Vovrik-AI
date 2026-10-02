class SmartAgentWidget extends HTMLElement {
    constructor() {
        super();
        this.attachShadow({ mode: 'open' });
        this.isOpen = false;
        this.messages = [];
        this.sessionToken = null;
        
        // Config from script tag or element attributes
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
            const res = await fetch(`${this.apiBase}/v1/session`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Widget-Public-Key': this.tenantKey
                },
                body: JSON.stringify({ url: window.location.href, title: document.title })
            });
            if (res.ok) {
                const data = await res.json();
                this.sessionToken = data.session_token;
                
                this.config = data.widget;
                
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
                }
                
                if (this.config && this.config.chips && this.config.chips.length > 0) {
                    this.addChips(this.config.chips);
                }
            } else {
                console.error("Failed to initialize session");
            }
        } catch (e) {
            console.error("Widget session error:", e);
        }
    }

    render() {
        this.shadowRoot.innerHTML = `
            <style>
                :host {
                    --primary: #2563eb;
                    --bg: #ffffff;
                    --text: #1f2937;
                    --radius: 12px;
                    --shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.1);
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
                }
                
                .widget-container {
                    position: fixed;
                    bottom: 20px;
                    right: 20px;
                    z-index: 999999;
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

                .chat-window {
                    display: none;
                    width: 380px;
                    height: 600px;
                    max-height: calc(100vh - 100px);
                    background: var(--bg);
                    border-radius: var(--radius);
                    box-shadow: var(--shadow);
                    margin-bottom: 20px;
                    flex-direction: column;
                    overflow: hidden;
                    border: 1px solid #e5e7eb;
                }

                .chat-window.open {
                    display: flex;
                }

                .header {
                    background: var(--primary);
                    color: white;
                    padding: 16px;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                }
                
                .header-title {
                    font-weight: 600;
                    font-size: 16px;
                }

                .close-btn {
                    background: transparent;
                    border: none;
                    color: white;
                    cursor: pointer;
                    font-size: 20px;
                    padding: 0;
                }

                .messages {
                    flex: 1;
                    padding: 16px;
                    overflow-y: auto;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    background: #f9fafb;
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
                
                .cards {
                    display: flex;
                    overflow-x: auto;
                    gap: 10px;
                    padding-top: 8px;
                    padding-bottom: 8px;
                    width: 100%;
                }
                
                .card {
                    min-width: 200px;
                    background: white;
                    border: 1px solid #e5e7eb;
                    border-radius: 8px;
                    padding: 12px;
                    flex-shrink: 0;
                }
                .card-img {
                    width: 100%;
                    height: 100px;
                    border-radius: 4px;
                    object-fit: cover;
                    background: linear-gradient(135deg, var(--primary) 0%, #f3f4f6 100%);
                    margin-bottom: 8px;
                }
                .card h4 { margin: 0 0 4px 0; font-size: 14px; color: var(--primary); }
                .card p { margin: 0 0 8px 0; font-size: 12px; color: #4b5563; }
                .card-actions {
                    display: flex;
                    gap: 8px;
                    margin-top: 8px;
                }
                .card-btn {
                    padding: 6px 12px;
                    font-size: 12px;
                    border-radius: 4px;
                    border: 1px solid var(--primary);
                    background: transparent;
                    color: var(--primary);
                    cursor: pointer;
                    flex: 1;
                    text-align: center;
                }
                .card-btn.primary {
                    background: var(--primary);
                    color: white;
                }
                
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
                    transition: all 0.2s;
                }
                .chip:hover {
                    background: var(--primary);
                    color: white;
                }
                .chip.used {
                    opacity: 0.5;
                    cursor: default;
                    pointer-events: none;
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
                
                .status {
                    font-size: 11px;
                    color: #6b7280;
                    text-align: center;
                    margin-bottom: 8px;
                    height: 14px;
                }
            </style>
            
            <div class="widget-container">
                <div class="chat-window">
                    <div class="header">
                        <div class="header-title">AI Guide</div>
                        <button class="close-btn">&times;</button>
                    </div>
                    <div class="messages" id="messages"></div>
                    <div class="chips" id="chipsContainer"></div>
                    <div class="status" id="statusText"></div>
                    <form class="input-area" id="chatForm">
                        <input type="text" id="chatInput" placeholder="Type a message..." autocomplete="off">
                        <button type="submit" id="sendBtn">
                            <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor">
                                <path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z"></path>
                            </svg>
                        </button>
                    </form>
                </div>
                <button class="launcher">
                    <svg viewBox="0 0 24 24">
                        <path d="M20 2H4c-1.1 0-2 .9-2 2v18l4-4h14c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm0 14H6l-2 2V4h16v12z"/>
                    </svg>
                </button>
            </div>
        `;
        this.messagesEl = this.shadowRoot.getElementById('messages');
        this.chipsEl = this.shadowRoot.getElementById('chipsContainer');
        this.statusEl = this.shadowRoot.getElementById('statusText');
    }

    setupEventListeners() {
        const launcher = this.shadowRoot.querySelector('.launcher');
        const chatWindow = this.shadowRoot.querySelector('.chat-window');
        const closeBtn = this.shadowRoot.querySelector('.close-btn');
        const chatForm = this.shadowRoot.getElementById('chatForm');
        const chatInput = this.shadowRoot.getElementById('chatInput');
        const sendBtn = this.shadowRoot.getElementById('sendBtn');

        launcher.addEventListener('click', () => {
            this.isOpen = !this.isOpen;
            chatWindow.classList.toggle('open', this.isOpen);
            if (this.isOpen) chatInput.focus();
        });

        closeBtn.addEventListener('click', () => {
            this.isOpen = false;
            chatWindow.classList.remove('open');
        });

        chatForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const text = chatInput.value.trim();
            if (!text || !this.sessionToken) return;
            
            chatInput.value = '';
            chatInput.disabled = true;
            sendBtn.disabled = true;
            this.chipsEl.innerHTML = ''; // Clear chips when user types
            
            this.addMessage({ role: 'user', content: text });
            await this.sendMessage(text);
            
            chatInput.disabled = false;
            sendBtn.disabled = false;
            chatInput.focus();
        });
    }

    addChips(chips) {
        this.chipsEl.innerHTML = '';
        for (const chip of chips) {
            const btn = document.createElement('button');
            btn.className = 'chip';
            btn.textContent = chip.label;
            btn.addEventListener('click', async () => {
                btn.classList.add('used');
                this.chipsEl.innerHTML = '';
                
                const chatInput = this.shadowRoot.getElementById('chatInput');
                const sendBtn = this.shadowRoot.getElementById('sendBtn');
                chatInput.disabled = true;
                sendBtn.disabled = true;
                
                this.addMessage({ role: 'user', content: chip.label });
                await this.sendMessage(chip.label);
                
                chatInput.disabled = false;
                sendBtn.disabled = false;
            });
            this.chipsEl.appendChild(btn);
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
    
    addCards(cards) {
        const container = document.createElement('div');
        container.className = 'cards';
        
        for (const card of cards) {
            const cardEl = document.createElement('div');
            cardEl.className = 'card';
            cardEl.innerHTML = \`
                \${card.image_url ? \`<img src="\${card.image_url}" class="card-img" alt="\${card.title}">\` : \`<div class="card-img"></div>\`}
                <h4>\${card.title}</h4>
                <p><strong>\${card.price}</strong></p>
                <p>\${card.reason}</p>
                <div class="card-actions">
                    <button class="card-btn primary">View Details</button>
                    <button class="card-btn">Tell me more</button>
                </div>
            \`;
            const tellMeMore = cardEl.querySelector('.card-btn:not(.primary)');
            tellMeMore.addEventListener('click', async () => {
                this.chipsEl.innerHTML = '';
                const msg = \`Tell me more about \${card.title}\`;
                this.addMessage({ role: 'user', content: msg });
                await this.sendMessage(msg);
            });
            container.appendChild(cardEl);
        }
        this.messagesEl.appendChild(container);
        this.scrollToBottom();
    }

    addContactActions(actions) {
        if (!actions || actions.length === 0) return;
        const container = document.createElement('div');
        container.className = 'cards';
        
        for (const action of actions) {
            const btn = document.createElement('button');
            btn.className = 'card-btn primary';
            btn.style.width = '100%';
            btn.style.marginTop = '8px';
            btn.style.display = 'flex';
            btn.style.alignItems = 'center';
            btn.style.justifyContent = 'center';
            btn.style.gap = '8px';
            
            // Simple icon based on kind
            const icon = action.kind === 'whatsapp' ? '💬' : '📞';
            btn.innerHTML = `<span>${icon}</span> <span>${action.label}</span>`;
            
            btn.addEventListener('click', () => {
                if (action.kind === 'whatsapp') {
                    window.open(`https://wa.me/${action.value.replace(/[^0-9]/g, '')}`, '_blank');
                } else if (action.kind === 'phone') {
                    window.open(`tel:${action.value}`, '_self');
                } else if (action.kind === 'link') {
                    window.open(action.value, '_blank');
                }
            });
            container.appendChild(btn);
        }
        this.messagesEl.appendChild(container);
        this.scrollToBottom();
    }

    scrollToBottom() {
        this.messagesEl.scrollTop = this.messagesEl.scrollHeight;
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
            
            let assistantMsgEl = null;
            let currentText = '';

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
                                this.statusEl.textContent = data.text;
                            } else if (this.currentEvent === 'delta') {
                                this.statusEl.textContent = '';
                                if (!assistantMsgEl) {
                                    assistantMsgEl = this.addMessage({ role: 'assistant', content: '' });
                                }
                                currentText += data.text;
                                assistantMsgEl.textContent = currentText;
                                this.scrollToBottom();
                            } else if (this.currentEvent === 'cards') {
                                this.addCards(data.cards);
                            } else if (this.currentEvent === 'contact_actions') {
                                this.addContactActions(data.actions);
                            } else if (this.currentEvent === 'done') {
                                this.statusEl.textContent = '';
                            }
                        } catch(e) {
                            console.error("Failed to parse SSE", e);
                        }
                    }
                }
            }
        } catch (e) {
            console.error("Stream error", e);
        }
    }
}

customElements.define('smart-agent-widget', SmartAgentWidget);

// Auto-inject to page
(function() {
    // Check if script tag has attributes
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
