"use client";

import { useQuery } from "@tanstack/react-query";
import { whatsappApi } from "../api/whatsappApi";
import { whatsappKeys } from "./keys";
import { WhatsAppTenantConfig } from "../types/whatsapp.types";

export function useWhatsAppConfigQuery() {
  return useQuery<WhatsAppTenantConfig>({
    queryKey: whatsappKeys.config(),
    queryFn: () => whatsappApi.getConfig(),
  });
}
