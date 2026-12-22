"use client";

import { useState } from "react";
import { useCatalogQuery, type CatalogItem } from "../../../query/queries";
import {
  useCreateCatalogMutation,
  useDeleteCatalogMutation,
  useUpdateCatalogMutation,
  type CatalogPayload,
} from "../../../query/mutations";

export interface CustomAttrRow {
  key: string;
  value: string;
}

export interface CatalogFormState {
  editingId: string | null;
  name: string;
  entityType: string;
  description: string;
  url: string;
  imageUrl: string;
  location: string;
  price: string;
  priceMode: "none" | "fixed" | "on_request";
  knowledge: string;
  customAttrs: CustomAttrRow[];
}

const EMPTY_FORM: CatalogFormState = {
  editingId: null,
  name: "",
  entityType: "offering",
  description: "",
  url: "",
  imageUrl: "",
  location: "",
  price: "",
  priceMode: "none",
  knowledge: "",
  customAttrs: [],
};

export function useCatalogManager() {
  const [search, setSearch] = useState("");
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [form, setForm] = useState<CatalogFormState>(EMPTY_FORM);

  const { data: items = [], isLoading } = useCatalogQuery();

  const closeModal = () => {
    setIsModalOpen(false);
    setForm(EMPTY_FORM);
  };

  const createMutation = useCreateCatalogMutation(closeModal);
  const updateMutation = useUpdateCatalogMutation(closeModal);
  const deleteMutation = useDeleteCatalogMutation();

  const openCreateModal = () => {
    setForm(EMPTY_FORM);
    setIsModalOpen(true);
  };

  const openEditModal = (item: CatalogItem) => {
    const attrs = item.attributes || {};
    const reserved = new Set(["url", "website", "image_url", "knowledge"]);
    const customAttrs: CustomAttrRow[] = Object.entries(attrs)
      .filter(([k, v]) => !reserved.has(k) && v !== null && v !== undefined)
      .map(([k, v]) => ({ key: k, value: typeof v === "string" ? v : JSON.stringify(v) }));

    const priceMode: CatalogFormState["priceMode"] =
      item.price_min !== null && item.price_min !== undefined
        ? "fixed"
        : item.price_state === "on_request"
        ? "on_request"
        : "none";

    setForm({
      editingId: item.id,
      name: item.name,
      entityType: item.entity_type || "offering",
      description: item.description || "",
      url: String(item.contact?.website || attrs.url || attrs.website || ""),
      imageUrl: String(item.media?.[0]?.url || attrs.image_url || ""),
      location: String(item.location?.landmark || item.location?.address || ""),
      price: item.price_min !== null && item.price_min !== undefined ? String(item.price_min) : "",
      priceMode,
      knowledge: String(attrs.knowledge || ""),
      customAttrs,
    });
    setIsModalOpen(true);
  };

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) return;

    const attributes: Record<string, any> = {};
    for (const row of form.customAttrs) {
      const k = row.key.trim();
      const v = row.value.trim();
      if (k && v) attributes[k] = v;
    }
    if (form.knowledge.trim()) attributes.knowledge = form.knowledge.trim();

    const cleanUrl = form.url.trim();
    const contact: Record<string, any> = {};
    if (cleanUrl) {
      contact.website = cleanUrl;
      attributes.url = cleanUrl;
    }

    const cleanImg = form.imageUrl.trim();
    const parsedPrice = form.priceMode === "fixed" && form.price ? parseFloat(form.price) : null;

    const payload: CatalogPayload = {
      name: form.name.trim(),
      description: form.description.trim(),
      entity_type: form.entityType.trim() || "offering",
      price_min: parsedPrice,
      price_state:
        parsedPrice !== null ? "live" : form.priceMode === "on_request" ? "on_request" : "unknown",
      currency: "INR",
      location: form.location.trim() ? { landmark: form.location.trim() } : {},
      media: cleanImg ? [{ url: cleanImg, type: "image" }] : [],
      contact,
      attributes,
    };

    if (form.editingId) {
      updateMutation.mutate({ id: form.editingId, item: payload });
    } else {
      createMutation.mutate(payload);
    }
  };

  const filteredItems = items.filter(
    (item) =>
      item.name.toLowerCase().includes(search.toLowerCase()) ||
      item.description?.toLowerCase().includes(search.toLowerCase()) ||
      item.entity_type?.toLowerCase().includes(search.toLowerCase())
  );

  return {
    search,
    setSearch,
    filteredItems,
    isLoading,
    isModalOpen,
    setIsModalOpen,
    form,
    setForm,
    openCreateModal,
    openEditModal,
    handleSave,
    deleteItem: (id: string) => deleteMutation.mutate(id),
    isSaving: createMutation.isPending || updateMutation.isPending,
    isDeleting: deleteMutation.isPending,
  };
}
