import re

with open('widget.js', 'r') as f:
    content = f.read()

new_css = '''            <style>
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
                .header-text-container {
                    display: flex;
                    flex-direction: column;
                    gap: 4px;
                }
                .header-title {
                    font-weight: 700;
                    font-size: 20px;
                    letter-spacing: -0.02em;
                    color: var(--white);
                }
                .header-subtitle {
                    font-size: 14px;
                    color: rgba(255, 255, 255, 0.85);
                    line-height: 1.4;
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
                    border: none;
                    border-radius: var(--radius-sm);
                    background: var(--primary);
                    cursor: pointer;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 10px;
                    color: var(--white);
                    font-weight: 600;
                    font-size: 15px;
                    text-decoration: none;
                    transition: transform 0.2s, box-shadow 0.2s;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                }
                .contact-btn:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 6px 16px rgba(0,0,0,0.15);
                }
                .contact-btn-whatsapp {
                    background: #25D366;
                }
                .contact-btn-phone {
                    background: #007AFF;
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
            </style>'''

new_content = re.sub(r'<style>.*?</style>', new_css, content, flags=re.DOTALL)

with open('widget.js', 'w') as f:
    f.write(new_content)
