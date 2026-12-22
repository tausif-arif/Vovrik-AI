"use client";

import { useEffect, useRef, useState } from "react";
import { fetchApi } from "../../../../../lib/api";
import { useSession } from "../../../../auth/hooks/useSession";

export function usePlayground(isOpen: boolean, onClose?: () => void) {
  const tenantId = useSession((s) => s.user?.tenant_id ?? null);
  const [apiKey, setApiKey] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const hostRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;

    async function loadKey() {
      setLoading(true);
      setError(null);
      try {
        const storageKey = tenantId ? `sa_playground_key_${tenantId}` : "sa_playground_key";
        const keys = await fetchApi("/admin/api-keys");
        let fullKey = typeof window !== "undefined" ? window.localStorage.getItem(storageKey) : null;

        if (fullKey) {
          const prefix = fullKey.split("_")[2];
          const isActive = Array.isArray(keys) && keys.some((k: any) => k.prefix === prefix && k.is_active);
          if (!isActive) fullKey = null;
        }

        if (!fullKey) {
          const created = await fetchApi("/admin/api-keys", {
            method: "POST",
            body: JSON.stringify({ label: "Playground Key", key_type: "widget_public" }),
          });
          fullKey = created.key;
          if (typeof window !== "undefined" && fullKey) {
            window.localStorage.setItem(storageKey, fullKey);
          }
        }

        if (active) setApiKey(fullKey);
      } catch (err: any) {
        if (active) setError(err?.message || "Failed to initialize playground");
      } finally {
        if (active) setLoading(false);
      }
    }

    setApiKey(null);
    void loadKey();
    return () => {
      active = false;
    };
  }, [isOpen, tenantId]);

  useEffect(() => {
    if (!isOpen || !apiKey || typeof document === "undefined") return;
    if (!document.querySelector('script[src^="/widget.js"]')) {
      const script = document.createElement("script");
      script.src = "/widget.js";
      script.async = true;
      document.body.appendChild(script);
    }
  }, [isOpen, apiKey]);

  useEffect(() => {
    if (!isOpen || !onClose) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    const host = hostRef.current;
    const onWidgetClose = () => onClose();

    window.addEventListener("keydown", onKeyDown);
    host?.addEventListener("smart-agent-close", onWidgetClose);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      host?.removeEventListener("smart-agent-close", onWidgetClose);
    };
  }, [isOpen, onClose, apiKey]);

  return { apiKey, loading, error, hostRef };
}
