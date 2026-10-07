"use client";

import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from "react";
import * as ToastPrimitive from "@radix-ui/react-toast";
import { CheckCircle2, AlertCircle, Info, X } from "lucide-react";

type ToastType = "success" | "error" | "info";

interface ToastItem {
  id: string;
  title: string;
  description?: string;
  type: ToastType;
}

interface ToastContextValue {
  toast: {
    success: (title: string, description?: string) => void;
    error: (title: string, description?: string) => void;
    info: (title: string, description?: string) => void;
  };
}

type ToastListener = (item: ToastItem) => void;
const toastListeners = new Set<ToastListener>();

export const toast = Object.assign(
  (titleOrOptions: string | { title: string; description?: string }) => {
    const title = typeof titleOrOptions === "string" ? titleOrOptions : titleOrOptions.title;
    const description = typeof titleOrOptions === "object" ? titleOrOptions.description : undefined;
    const id = Math.random().toString(36).substring(2, 9);
    toastListeners.forEach((fn) => fn({ id, title, description, type: "success" }));
  },
  {
    success: (title: string, description?: string) => {
      const id = Math.random().toString(36).substring(2, 9);
      toastListeners.forEach((fn) => fn({ id, title, description, type: "success" }));
    },
    error: (title: string, description?: string) => {
      const id = Math.random().toString(36).substring(2, 9);
      toastListeners.forEach((fn) => fn({ id, title, description, type: "error" }));
    },
    info: (title: string, description?: string) => {
      const id = Math.random().toString(36).substring(2, 9);
      toastListeners.forEach((fn) => fn({ id, title, description, type: "info" }));
    },
  }
);

const ToastContext = createContext<ToastContextValue>({ toast });

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  useEffect(() => {
    const handleToast = (item: ToastItem) => {
      setToasts((prev) => [...prev, item]);
    };
    toastListeners.add(handleToast);
    return () => {
      toastListeners.delete(handleToast);
    };
  }, []);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  return (
    <ToastContext.Provider value={{ toast }}>
      <ToastPrimitive.Provider swipeDirection="right" duration={4500}>
        {children}

        {toasts.map((t) => (
          <ToastPrimitive.Root
            key={t.id}
            onOpenChange={(open) => {
              if (!open) removeToast(t.id);
            }}
            className={`
              pointer-events-auto flex items-start gap-3 w-80 max-w-[calc(100vw-32px)] p-3.5 
              bg-canvas border border-hairline rounded-md shadow-level-4
              transition-all duration-200 animate-in fade-in slide-in-from-bottom-3
            `}
          >
            {/* Status Icon */}
            <div className="shrink-0 mt-0.5">
              {t.type === "success" && (
                <CheckCircle2 className="w-4 h-4 text-emerald-600 stroke-[2.2]" />
              )}
              {t.type === "error" && (
                <AlertCircle className="w-4 h-4 text-error stroke-[2.2]" />
              )}
              {t.type === "info" && (
                <Info className="w-4 h-4 text-link stroke-[2.2]" />
              )}
            </div>

            {/* Toast Message */}
            <div className="flex-1 min-w-0">
              <ToastPrimitive.Title className="text-xs font-semibold text-ink leading-tight">
                {t.title}
              </ToastPrimitive.Title>
              {t.description && (
                <ToastPrimitive.Description className="text-xs text-body mt-0.5 leading-snug">
                  {t.description}
                </ToastPrimitive.Description>
              )}
            </div>

            {/* Dismiss Button */}
            <ToastPrimitive.Close 
              className="shrink-0 text-mute hover:text-ink transition cursor-pointer p-0.5"
              aria-label="Close"
            >
              <X className="w-3.5 h-3.5" />
            </ToastPrimitive.Close>
          </ToastPrimitive.Root>
        ))}

        <ToastPrimitive.Viewport className="fixed bottom-4 right-4 z-[9999] pointer-events-none flex flex-col gap-2 m-0 p-0 list-none outline-none" />
      </ToastPrimitive.Provider>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
