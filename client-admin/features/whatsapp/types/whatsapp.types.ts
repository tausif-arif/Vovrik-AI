export interface WhatsAppTenantConfig {
  is_connected: boolean;
  is_enabled: boolean;
  phone_number_id: string | null;
  business_phone_number: string | null;
  has_access_token: boolean;
  access_token_preview: string | null;
  webhook_url: string;
  verify_token: string;
}

export interface WhatsAppTenantConfigUpdatePayload {
  phone_number_id: string;
  access_token?: string;
  business_phone_number?: string;
  is_enabled: boolean;
}

export interface WhatsAppAdminTestSendPayload {
  to_phone: string;
  use_template?: boolean;
  message?: string;
}

export interface WhatsAppAdminTestSendResult {
  status: string;
  to: string;
  type: string;
}
