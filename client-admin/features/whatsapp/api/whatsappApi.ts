import { fetchApi } from "../../../lib/api";
import {
  WhatsAppAdminTestSendPayload,
  WhatsAppAdminTestSendResult,
  WhatsAppEmbeddedSignupPayload,
  WhatsAppMetaAppInfo,
  WhatsAppTenantConfig,
  WhatsAppTenantConfigUpdatePayload,
} from "../types/whatsapp.types";

export const whatsappApi = {
  getConfig: async (): Promise<WhatsAppTenantConfig> => {
    return fetchApi("/admin/integrations/whatsapp");
  },

  getMetaAppInfo: async (): Promise<WhatsAppMetaAppInfo> => {
    return fetchApi("/admin/integrations/whatsapp/meta-app-info");
  },

  quickConnect: async (): Promise<WhatsAppTenantConfig> => {
    return fetchApi("/admin/integrations/whatsapp/quick-connect", {
      method: "POST",
    });
  },

  embeddedSignup: async (
    payload: WhatsAppEmbeddedSignupPayload
  ): Promise<WhatsAppTenantConfig> => {
    return fetchApi("/admin/integrations/whatsapp/embedded-signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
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
