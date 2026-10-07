"use client";

import { useConversationList, Message } from "./hooks/useConversationList";
import { ConversationSidebar } from "./components/ConversationSidebar";
import { TranscriptView } from "./components/TranscriptView";
import { TeachAgentModal } from "./components/TeachAgentModal";

export default function ConversationList() {
  const {
    filter,
    setFilter,
    search,
    setSearch,
    selectedConv,
    setSelectedConv,
    improvingMsg,
    setImprovingMsg,
    improveText,
    setImproveText,
    conversations,
    messages,
    isLoading,
    isLoadingMessages,
    handleImprove,
    isSavingKnowledge,
  } = useConversationList();

  return (
    <div className="flex h-full overflow-hidden bg-canvas-soft text-ink font-sans relative">
      <ConversationSidebar
        conversations={conversations}
        selectedConv={selectedConv}
        onSelectConv={setSelectedConv}
        filter={filter}
        onFilterChange={setFilter}
        search={search}
        onSearchChange={setSearch}
        isLoading={isLoading}
      />

      <TranscriptView
        selectedConv={selectedConv}
        messages={messages}
        isLoadingMessages={isLoadingMessages}
        onBack={() => setSelectedConv(null)}
        onTeachAgent={(msg: Message) => {
          setImprovingMsg(msg);
          setImproveText(msg.content);
        }}
      />

      <TeachAgentModal
        improvingMsg={improvingMsg}
        onClose={() => setImprovingMsg(null)}
        improveText={improveText}
        onTextChange={setImproveText}
        onSave={handleImprove}
        isSaving={isSavingKnowledge}
      />
    </div>
  );
}

export { ConversationList };
