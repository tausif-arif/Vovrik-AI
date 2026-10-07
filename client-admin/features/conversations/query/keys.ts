export const conversationKeys = {
  all: ["conversations"] as const,
  list: () => [...conversationKeys.all, "list"] as const,
  messages: (conversationId?: string) => [...conversationKeys.all, "messages", conversationId] as const,
};
