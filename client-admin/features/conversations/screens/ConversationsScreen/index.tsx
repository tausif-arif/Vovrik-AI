"use client";

import ConversationList from "../../components/ConversationList";

export function ConversationsScreen() {
  return (
    <div className="flex h-full flex-col overflow-hidden bg-canvas-soft">
      <ConversationList />
    </div>
  );
}

export default ConversationsScreen;
