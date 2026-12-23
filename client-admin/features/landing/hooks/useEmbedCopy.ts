"use client";

import { useState } from "react";

export const EMBED_SNIPPET =
  '<script src="https://vovrik.com/widget.js" data-tenant="your_key" async></script>';

export function useEmbedCopy() {
  const [copied, setCopied] = useState(false);

  const copyScript = () => {
    navigator.clipboard.writeText(EMBED_SNIPPET);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return { copied, copyScript, snippet: EMBED_SNIPPET };
}
