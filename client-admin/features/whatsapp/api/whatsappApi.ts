import { fetchApi } from "../../../lib/api";
import {
  WhatsAppAdminTestSendPayload,
  WhatsAppAdminTestSendResult,
  WhatsAppTenantConfig,
  WhatsAppTenantConfigUpdatePayload,
} from "../types/whatsapp.types";

export const whatsappApi = {
  getConfig: async (): Promise<WhatsAppTenantConfig> => {
    return fetchApi("/admin/integrations/whatsapp");
  },

  updateConfig: async (
    payload: WhatsAppTenantConfigUpdatePayload
  ): Promise<WhatsAppTenantConfig> => {
    return fetchApi("/admin/integrations/whatsapp", {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  },

  disconnect: async (): Promise<{ status: string }> => {
    return fetchApi("/admin/integrations/whatsapp/disconnect", {
      method: "POST",
    });
  },

  testSend: async (
    payload: WhatsAppAdminTestSendPayload
  ): Promise<WhatsAppAdminTestSendResult> => {
    return fetchApi("/admin/integrations/whatsapp/test-send", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
};
