"use client";

import { useState } from "react";
import { fetchApi } from "../../../../../lib/api";
import { useKnowledgeQuery, type KnowledgeDoc } from "../../../query/queries";
import {
  useDeleteKnowledgeMutation,
  useUpdateKnowledgeMutation,
  useUploadKnowledgeMutation,
} from "../../../query/mutations";

export function useKnowledgeManager() {
  const [search, setSearch] = useState("");
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [loadingDoc, setLoadingDoc] = useState(false);

  const { data: docs = [], isLoading } = useKnowledgeQuery();

  const closeModal = () => {
    setIsModalOpen(false);
    setEditingId(null);
    setTitle("");
    setText("");
  };

  const uploadMutation = useUploadKnowledgeMutation(closeModal);
  const updateMutation = useUpdateKnowledgeMutation(closeModal);
  const deleteMutation = useDeleteKnowledgeMutation();

  const openCreateModal = () => {
    setEditingId(null);
    setTitle("");
    setText("");
    setIsModalOpen(true);
  };

  const openEditModal = async (doc: KnowledgeDoc) => {
    setEditingId(doc.id);
    setTitle(doc.title);
    setText(doc.raw_text || "");
    setIsModalOpen(true);

    if (!doc.raw_text) {
      setLoadingDoc(true);
      try {
        const detail = await fetchApi(`/admin/knowledge/${doc.id}`);
        if (detail?.raw_text) {
          setText(detail.raw_text);
        } else {
          const chunks = await fetchApi(`/admin/knowledge/chunks?document_id=${doc.id}`);
          if (Array.isArray(chunks)) {
            setText(chunks.map((c: any) => c.content).join("\n\n"));
          }
        }
      } catch {
        // Keep current text if fetch fails
      } finally {
        setLoadingDoc(false);
      }
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !text.trim()) return;
    if (editingId) {
      updateMutation.mutate({ id: editingId, title: title.trim(), text: text.trim() });
    } else {
      uploadMutation.mutate({ title: title.trim(), text: text.trim() });
    }
  };

  const filteredDocs = docs.filter(
    (d) =>
      d.title.toLowerCase().includes(search.toLowerCase()) ||
      d.raw_text?.toLowerCase().includes(search.toLowerCase())
  );

  return {
    search,
    setSearch,
    filteredDocs,
    isLoading,
    isModalOpen,
    setIsModalOpen,
    editingId,
    title,
    setTitle,
    text,
    setText,
    loadingDoc,
    openCreateModal,
    openEditModal,
    handleSubmit,
    deleteDoc: (id: string) => deleteMutation.mutate(id),
    isSaving: uploadMutation.isPending || updateMutation.isPending,
    isDeleting: deleteMutation.isPending,
  };
}
