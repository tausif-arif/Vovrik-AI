# TASK B: MESSENGER-STYLE HOME SCREEN DRIVEN ENTIRELY BY TENANT CONFIG
Read the existing widget first. Keep the chat engine; restructure the shell. Pattern inspiration: Intercom-style messenger home. Do not copy any brand assets or text.

## Shell
Panel with a bottom tab bar: Home | Chat (conversation history, unread badge) | optional Explore (browse catalog). Tabs are enabled per tenant config. Header area uses a brand-color gradient that fades into white; content is floating white cards with soft shadows; skeleton loading; cached last-known config if the network fails; mobile full-height sheet with safe-area insets; reduced-motion respected; keyboard and screen-reader accessible.

## Home = ordered list of blocks from tenant config JSON (one generic renderer)
Block types: hero (greeting, avatar, assistant label "AI assistant"), ask_anything (opens chat with the typed text), resume_conversation, announcement (title, body, link, start/end date), info_status (hours, "usually replies in..."), quick_actions (start a task flow such as plan_visit), featured_items (query-driven from the catalog, e.g. top festivals or places by tag), link_cards (icon, title, subtitle, URL or internal flow), faq_list (top questions from knowledge), contact_actions (WhatsApp/call/email built from a number plus a message template; never raw URLs from the client).
Blocks support: scheduling, ordering, enable/disable, page-aware visibility (e.g. show festival block on the festival page), and per-block analytics events (impressions, clicks).
Adding a new block type must need only: one JSON schema, one renderer, one entry in the block registry.

## Acceptance tests (with screenshots on desktop and mobile)
B1 Change the greeting and reorder two blocks in the config: the widget updates without redeploy.
B2 Two tenants (tourism and clinic) render completely different homes from the same widget bundle.
B3 An announcement with an end date disappears after that date (test by faking the clock).
B4 featured_items shows real catalog items and changes when the catalog changes.
B5 Clicking quick action "Plan my visit" opens chat directly in that task flow.
B6 contact_actions builds a valid wa.me link with the prefilled message from number + template.
B7 Offline: the last cached config renders.
B8 Accessibility audit passes basic WCAG AA checks.

## Bans
No hardcoded business text in the widget code, 

# TASK C: REDESIGN THE CLIENT DASHBOARD AND BUILD ONBOARDING
Goal: a non-technical business owner goes from zero to a live, working agent in under 10 minutes, and can edit anything in a few clicks. Read the existing dashboard first; reuse working API endpoints; replace the UI.

## Principles
1. No page scrolls vertically at 1440x900 or 1280x720. Use a fixed-height app shell; only lists/panels scroll internally.
2. Everything is click-to-edit with autosave and undo. No giant forms, no bottom "Save" button.
3. A live widget preview is always visible next to design/settings controls.
4. Prefill, don't ask: the system proposes, the client approves.
5. Hide complexity: developer tools live under Advanced (internal only).

## Navigation (5 items, replacing the current 11)
Home | Conversations | Train | Design | Settings. Mapping: Leads, Feedback, Conversations merge into Conversations (filters: leads, low-rated, unanswered). Knowledge + Catalog + Content gaps merge into Train. My agent + Domains split into Design (look, greeting, home blocks, chips) and Settings (contacts, domains, team, usage). Traces and Usage detail go to Advanced.

## First-run onboarding wizard (one screen per step, progress bar, skippable)
1. Enter website URL > crawl (pages, logo, brand colors, contact details, FAQs, offerings).
2. Review what we found: cards to accept/edit/remove (business summary, services or catalog candidates, FAQs).
3. Contacts: phone number + message template per action (WhatsApp, call); the system builds the links. Clients never paste raw URLs.
4. Look and first message: logo, brand color, assistant name, greeting, suggested chips (AI-proposed, drag to reorder, one-click add/remove).
5. Test: 5 AI-suggested test questions in the playground with pass/fail hints.
6. Go live: copy snippet, verify the domain.

## Home screen
Setup checklist while incomplete. After that: a "Needs attention" list (unanswered questions to teach, low-rated chats, new leads), plus 3 to 4 numbers max.

## Train
Tabs: Documents and pages, Catalog (table with inline cell editing, import, bulk actions), Gaps (questions the agent could not answer, each with an inline "Add answer" box that saves to knowledge and offers "Re-test now").
"Improve this answer": on any message in Conversations, a side panel lets the client type the missing fact or pick a source, save, and instantly re-run the question.

## Design
Split view: controls on the left (tabs/accordions), live preview on the right. Clicking an element in the preview selects its control. Home blocks editor (add, reorder, toggle, schedule) matching the widget's block system. "Suggest with AI" buttons for greetings, chips, and descriptions.

## Playground
A slide-over drawer available from every page, not an inline section.

## Speed features
Command palette (Cmd+K) to jump or add; keyboard shortcuts; undo/redo; bulk edit; optimistic updates.

## Acceptance tests (report click counts and attach screenshots at 1440x900 and 1280x720)
C1 Onboarding from a website URL (use the Namsai site) to a live demo in under 10 minutes.
C2 Add a catalog item in 3 clicks or fewer.
C3 Change the greeting and see the preview update live with no save button.
C4 No page-level vertical scroll at the two resolutions above.
C5 Gap > add answer > re-test works end to end and the agent now answers correctly.
C6 Conversations: filter to low-rated, open one, use "Improve this answer".
C7 A new user can find where to change the WhatsApp number without instructions (describe the path).

## Bans
No developer jargon in client-facing UI (no "traces", "namespace", "retrieval"). No long forms. No features beyond this document.