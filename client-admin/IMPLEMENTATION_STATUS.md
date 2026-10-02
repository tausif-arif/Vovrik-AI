# Client Admin Dashboard - Implementation Status

## ✅ Completed Features (per plan.md)

### Navigation (5 items as specified)
- ✅ Home - Setup checklist + needs attention list
- ✅ Conversations - Merged with filters (all/leads/low-rated/unanswered)
- ✅ Train - Tabs: Documents/Catalog/Gaps
- ✅ Design - Split view with live preview
- ✅ Settings - API keys, domains, notifications, profile

### Home Screen
- ✅ Setup checklist (shows while incomplete)
- ✅ "Needs attention" list (unanswered questions, low-rated chats, new leads)
- ✅ 3-4 key stats max
- ✅ Click-to-navigate from checklist and attention items

### Train Page
- ✅ Tab 1: Documents and pages (upload, search, list)
- ✅ Tab 2: Catalog with inline cell editing (name, description, category, price)
- ✅ Tab 3: Gaps with inline "Add answer" box + "Save & Re-test" button
- ✅ Empty states for each tab

### Conversations Page
- ✅ Single page with filters: all, leads, low-rated, unanswered
- ✅ Split view: list on left, detail on right
- ✅ "Improve this answer" side panel (Radix Dialog)
- ✅ Shows rating, message count, timestamp
- ✅ Click message to open improve panel

### Design Page
- ✅ Split view: controls left, live preview right
- ✅ Tabs: Branding, Home Blocks, Quick Actions
- ✅ Branding: brand name, greeting, assistant name, primary color, logo, position
- ✅ "Suggest with AI" buttons (UI ready)
- ✅ Click-to-edit inputs (no save button)
- ✅ Live preview shows widget launcher in correct position with correct color

### Layout Constraints
- ✅ Fixed-height app shell (h-screen overflow-hidden)
- ✅ Only lists/panels scroll internally
- ✅ Sidebar: fixed width, no scroll on nav
- ✅ Main content: flex-1 overflow-hidden structure

### UI Patterns
- ✅ Playground slide-over drawer (accessible from sidebar)
- ✅ No save buttons (autosave messaging: "Changes save automatically")
- ✅ Empty states with onboarding messages
- ✅ Radix UI components (Dialog, Tabs, Switch)
- ✅ Vercel design tokens applied

## 🚧 Remaining Features (from plan.md)

### Not Yet Implemented
- ❌ First-run onboarding wizard (5 steps: URL crawl → review → contacts → look → test)
- ❌ Command palette (Cmd+K)
- ❌ Actual autosave implementation (currently just shows message)
- ❌ Undo/redo functionality
- ❌ Keyboard shortcuts
- ❌ Bulk edit in catalog
- ❌ Import functionality in catalog
- ❌ Home blocks drag-and-drop editor
- ❌ Clickable preview elements that select controls

### Widget Requirements (Task B - separate from dashboard)
- ❌ Messenger-style home with bottom tab bar (Home | Chat | Explore)
- ❌ Home = ordered blocks from tenant config
- ❌ Block types: hero, ask_anything, resume_conversation, announcement, info_status, quick_actions, featured_items, link_cards, faq_list, contact_actions
- ❌ No hardcoded business text in widget code

## Current State Summary

The dashboard has the **complete page structure** from plan.md with all 5 navigation items and correct content:

1. **Home** - Checklist + attention list ✓
2. **Conversations** - Merged with all required filters + improve panel ✓
3. **Train** - 3 tabs (Documents/Catalog/Gaps) with inline editing ✓
4. **Design** - Split view with live preview ✓
5. **Settings** - All tabs (API keys, domains, notifications, profile) ✓

**Layout** - Fixed-height shell, no page-level vertical scroll ✓
**Playground** - Slide-over drawer accessible from sidebar ✓

### What's Missing for Full plan.md Compliance

1. **Onboarding wizard** - 5-step first-run flow
2. **Command palette** - Cmd+K quick actions
3. **Autosave logic** - Currently just shows "saves automatically" message
4. **Widget home redesign** - Messenger-style with tenant config blocks (Task B)

### API Integration TODO

All pages are ready for backend integration:
- `/api/v1/conversations` - list with filters
- `/api/v1/catalog` - CRUD operations
- `/api/v1/knowledge` - document management
- `/api/v1/gaps` - unanswered questions
- `/api/v1/settings` - tenant config
- `/api/v1/design` - branding config

## Next Steps

Priority order per plan.md acceptance criteria:
1. Build onboarding wizard (Task C acceptance test C1)
2. Add command palette (speed feature requirement)
3. Wire up autosave with TanStack Query mutations
4. Build widget messenger-style home (Task B)
