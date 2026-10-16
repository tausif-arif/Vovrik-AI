export const whatsappKeys = {
  all: ["whatsapp"] as const,
  config: () => [...whatsappKeys.all, "config"] as const,
};
