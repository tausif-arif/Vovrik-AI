export interface WhatsAppTenantConfig {
  is_connected: boolean;
  is_enabled: boolean;
  phone_number_id: string | null;
  business_phone_number: string | null;
  verified_name?: string | null;
  quality_rating?: string | null;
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
  message_id?: string | null;
  wa_id?: string | null;
}

export interface WhatsAppMetaAppInfo {
  app_id: string | null;
  config_id?: string | null;
  has_platform_default: boolean;
  platform_phone_number: string | null;
}

export interface WhatsAppEmbeddedSignupPayload {
  code?: string;
  access_token?: string;
  phone_number_id?: string;
  waba_id?: string;
  business_phone_number?: string;
}

