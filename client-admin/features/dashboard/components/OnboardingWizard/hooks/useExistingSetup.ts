"use client";

import { useEffect, useState } from "react";
import { fetchApi } from "../../../../../lib/api";
import type { ActionItem, CrawledPage, OfferingItem } from "../types";

export interface ExistingSetupTarget {
  setUrl: (v: string) => void;
  setBusinessName: (v: string) => void;
  setBusinessDescription: (v: string) => void;
  setBusinessType: (v: string) => void;
  setGreeting: (v: string) => void;
  setBrandColor: (v: string) => void;
  setChips: (v: string[]) => void;
  setOfferings: (v: OfferingItem[]) => void;
  setCustomerTasks: (v: any[]) => void;
  setRequiredInformation: (v: Record<string, any>) => void;
  setActions: (v: ActionItem[]) => void;
  setExtractedKnowledge: (v: string) => void;
  setCrawledPages: (v: CrawledPage[]) => void;
  onExistingLoaded: () => void;
}

function isPublicOrigin(value: unknown): value is string {
  if (typeof value !== "string" || !value.startsWith("http")) return false;
  try {
    const { hostname } = new URL(value);
    return hostname !== "localhost" && hostname !== "127.0.0.1" && hostname !== "[::1]";
  } catch {
    return false;
  }
}

export function useExistingSetup(target: ExistingSetupTarget) {
  const [isLoadingExisting, setIsLoadingExisting] = useState(true);
  const [hasPreviousSetup, setHasPreviousSetup] = useState(false);
  const [lockedDomain, setLockedDomain] = useState("");
  const [previousSummary, setPreviousSummary] = useState<{
    businessName: string;
    sourceUrl: string;
    offeringsCount: number;
    docsCount: number;
  } | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [agentRes, catalogRes, knowledgeRes, domainsRes] = await Promise.allSettled([
          fetchApi("/admin/agent"),
          fetchApi("/admin/catalog"),
          fetchApi("/admin/knowledge"),
          fetchApi("/admin/domains"),
        ]);

        if (cancelled) return;

        const agent = agentRes.status === "fulfilled" ? agentRes.value : null;
        const settings = (agent?.settings || {}) as Record<string, any>;
        const catalog = catalogRes.status === "fulfilled" && Array.isArray(catalogRes.value)
          ? catalogRes.value
          : [];
        const docs = knowledgeRes.status === "fulfilled" && Array.isArray(knowledgeRes.value)
          ? knowledgeRes.value
          : [];
        const domains = domainsRes.status === "fulfilled" && Array.isArray(domainsRes.value)
          ? domainsRes.value
          : [];

        const firstUrlDoc = docs.find((d: any) => isPublicOrigin(d?.source_ref));
        const firstDomain = domains.find((d: any) => isPublicOrigin(d?.origin));
        const firstOfferingUrl = catalog
          .map((item: any) => item?.contact?.website || item?.attributes?.url)
          .find((u: unknown) => isPublicOrigin(u));

        let offeringOrigin = "";
        if (firstOfferingUrl) {
          try {
            offeringOrigin = new URL(firstOfferingUrl).origin;
          } catch {
            offeringOrigin = "";
          }
        }

        const savedSourceUrl = isPublicOrigin(settings.source_url)
          ? settings.source_url
          : isPublicOrigin(settings.website_url)
          ? settings.website_url
          : firstUrlDoc?.source_ref || firstDomain?.origin || offeringOrigin || "";

        const hasData =
          Boolean(savedSourceUrl) ||
          catalog.length > 0 ||
          docs.length > 0 ||
          Boolean(settings.business_name);

        if (!hasData) return;

        if (savedSourceUrl) {
          target.setUrl(savedSourceUrl);
          target.setCrawledPages([{ path: "/", url: savedSourceUrl, status: "indexed" }]);
          setLockedDomain(savedSourceUrl);
        }

        const resolvedName = String(settings.business_name || agent?.tenant_name || "").trim();
        if (resolvedName) target.setBusinessName(resolvedName);
        if (settings.business_description) target.setBusinessDescription(String(settings.business_description));
        if (settings.business_type) target.setBusinessType(String(settings.business_type));
        if (settings.greeting) target.setGreeting(String(settings.greeting));

        const savedColor = settings.branding?.primary_color || settings.brand_color;
        if (typeof savedColor === "string" && savedColor.startsWith("#")) {
          target.setBrandColor(savedColor);
        }

        if (Array.isArray(settings.chips) && settings.chips.length > 0) {
          target.setChips(
            settings.chips
              .map((c: any) => (typeof c === "string" ? c : String(c?.label || "")))
              .filter(Boolean)
          );
        }

        if (Array.isArray(settings.actions) && settings.actions.length > 0) {
          target.setActions(settings.actions);
        }
        if (Array.isArray(settings.customer_tasks) && settings.customer_tasks.length > 0) {
          target.setCustomerTasks(settings.customer_tasks);
        }
        if (settings.required_information && typeof settings.required_information === "object") {
          target.setRequiredInformation(settings.required_information);
        }

        if (catalog.length > 0) {
          target.setOfferings(
            catalog.map((item: any) => ({
              name: item.name,
              type: item.entity_type || "Offering",
              description: item.description || "",
              image_url: item.media?.[0]?.url || null,
              price_state: item.price_state || "unknown",
              price_min: item.price_min ?? undefined,
              currency: item.currency || "USD",
              attributes: {
                ...(item.attributes || {}),
                ...(item.contact?.website && !item.attributes?.url ? { url: item.contact.website } : {}),
              },
            }))
          );
        }

        const combinedKnowledge = docs
          .map((d: any) => (d?.raw_text ? `### ${d.title || "Knowledge"}\n${d.raw_text}` : ""))
          .filter(Boolean)
          .join("\n\n");
        if (combinedKnowledge) {
          target.setExtractedKnowledge(combinedKnowledge);
        }

        setHasPreviousSetup(true);
        setPreviousSummary({
          businessName: resolvedName || "Workspace",
          sourceUrl: savedSourceUrl,
          offeringsCount: catalog.length,
          docsCount: docs.length,
        });
        target.onExistingLoaded();
      } finally {
        if (!cancelled) setIsLoadingExisting(false);
      }
    }

    load();
    return () => {
      cancelled = true;
    };
  }, []);

  return { isLoadingExisting, hasPreviousSetup, lockedDomain, previousSummary };
}
