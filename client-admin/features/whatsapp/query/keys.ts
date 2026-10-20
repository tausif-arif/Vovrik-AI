export const whatsappKeys = {
  all: ["whatsapp"] as const,
  config: () => [...whatsappKeys.all, "config"] as const,
  appInfo: () => [...whatsappKeys.all, "appInfo"] as const,
};
