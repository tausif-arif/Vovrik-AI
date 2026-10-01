/**
 * Knowledge tab: teach the agent, and create the key that embeds it.
 *
 * Two jobs, one screen, because they are the two steps of going live and a client
 * should not have to hunt for either. Uploading is plain text on purpose (app.md L83
 * puts website/PDF/menu ingestion later): the client pastes their policies, FAQ or
 * product sheet, and the server chunks, embeds and indexes it immediately.
 *
 * The key is shown exactly once, with a copy button and an embed snippet, because the
 * secret is stored as a peppered HMAC and genuinely cannot be shown again.
 */
"use client";

import { useEffect, useState } from "react";

import { ApiError } from "../../../../shared/api/client";
import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import {
  createApiKey,
  deleteDocument,
  fetchApiKeys,
  fetchKnowledge,
  revokeApiKey,
  uploadDocument,
  type ApiKey,
  type Document,
} from "../../api/dashboardApi";

type Props = { onChanged: () => void };

export function KnowledgeTab({ onChanged }: Props) {
  const [documents, setDocuments] = useState<Document[] | null>(null);
  const [keys, setKeys] = useState<ApiKey[] | null>(null);

  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [uploading, setUploading] = useState(false);
  const [note, setNote] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);

  const [keyLabel, setKeyLabel] = useState("");
  const [minting, setMinting] = useState(false);
  const [freshKey, setFreshKey] = useState<{ key: string; label: string } | null>(null);

  async function reload() {
    const [docs, keyList] = await Promise.all([fetchKnowledge(), fetchApiKeys()]);
    setDocuments(docs);
    setKeys(keyList);
  }

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [docs, keyList] = await Promise.all([fetchKnowledge(), fetchApiKeys()]);
        if (cancelled) return;
        setDocuments(docs);
        setKeys(keyList);
      } catch {
        if (!cancelled) {
          setNote({ tone: "bad", text: "Could not load your knowledge base." });
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  async function upload() {
    setUploading(true);
    setNote(null);
    try {
      const result = await uploadDocument(title.trim(), text.trim());
      setNote({
        tone: "ok",
        text: result.created
          ? `Added "${result.title}" — ${result.chunks_indexed} chunk(s) indexed. ${result.note}`
          : `"${result.title}" was already in your knowledge base.`,
      });
      setTitle("");
      setText("");
      await reload();
      onChanged();
    } catch (caught) {
      setNote({
        tone: "bad",
        text: caught instanceof ApiError ? caught.message : "Upload failed.",
      });
    } finally {
      setUploading(false);
    }
  }

  async function remove(documentId: string) {
    await deleteDocument(documentId).catch(() => undefined);
    await reload();
    onChanged();
  }

  async function mintKey() {
    setMinting(true);
    setNote(null);
    try {
      const created = await createApiKey(
        keyLabel.trim() || "Widget key",
        "widget_public",
      );
      setFreshKey({ key: created.key, label: created.label });
      setKeyLabel("");
      await reload();
      onChanged();
    } catch (caught) {
      setNote({
        tone: "bad",
        text: caught instanceof ApiError ? caught.message : "Could not create a key.",
      });
    } finally {
      setMinting(false);
    }
  }

  async function revoke(keyId: string) {
    await revokeApiKey(keyId).catch(() => undefined);
    setFreshKey(null);
    await reload();
    onChanged();
  }

  return (
    <div className="flex flex-col gap-6">
      {note ? (
        <p className={note.tone === "ok" ? "text-sm text-ink" : "text-sm text-error-deep"}>
          {note.text}
        </p>
      ) : null}

      <Card className="flex flex-col gap-4">
        <div>
          <h2 className="text-base font-semibold text-ink">Teach your agent</h2>
          <p className="text-sm text-mute">
            Paste anything your agent should be able to answer from — policies, pricing,
            FAQs, product sheets. Your agent will only use this, so it will never invent
            a fact.
          </p>
        </div>
        <input
          className="h-10 rounded-sm border border-hairline bg-canvas px-3 text-sm"
          placeholder="Title, e.g. Delivery and returns policy"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
        />
        <textarea
          className="min-h-40 rounded-sm border border-hairline bg-canvas px-3 py-2 text-sm"
          placeholder="Paste your text here..."
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
        <div className="flex justify-end">
          <Button
            onClick={upload}
            loading={uploading}
            disabled={title.trim().length === 0 || text.trim().length < 20}
          >
            Upload
          </Button>
        </div>
        {text.trim().length > 0 && text.trim().length < 20 ? (
          <p className="text-xs text-mute">Add a little more detail before uploading.</p>
        ) : null}
      </Card>

      <Card className="overflow-hidden !p-0">
        <div className="border-b border-hairline px-6 py-4">
          <h2 className="text-base font-semibold text-ink">Your knowledge base</h2>
        </div>
        {!documents ? (
          <p className="px-6 py-6 text-sm text-mute">Loading...</p>
        ) : documents.length === 0 ? (
          <p className="px-6 py-10 text-center text-sm text-mute">
            Nothing uploaded yet. Add your first document above and your agent can start
            answering.
          </p>
        ) : (
          <table className="w-full text-sm">
            <tbody>
              {documents.map((doc) => (
                <tr key={doc.id} className="border-t border-hairline">
                  <td className="px-6 py-3">
                    <p className="font-medium text-ink">{doc.title}</p>
                    <p className="text-xs text-mute">
                      {doc.chunks} chunk(s) · {doc.indexed} indexed
                    </p>
                  </td>
                  <td className="px-6 py-3 text-right">
                    <Button size="sm" variant="ghost" onClick={() => remove(doc.id)}>
                      Delete
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <Card className="flex flex-col gap-4">
        <div>
          <h2 className="text-base font-semibold text-ink">Website key</h2>
          <p className="text-sm text-mute">
            Create a key, then paste the snippet into your site. The key is not a secret;
            your allowed domains are what actually restrict it.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <input
            className="h-10 min-w-48 flex-1 rounded-sm border border-hairline bg-canvas px-3 text-sm"
            placeholder="Label, e.g. Main website"
            value={keyLabel}
            onChange={(event) => setKeyLabel(event.target.value)}
          />
          <Button onClick={mintKey} loading={minting}>
            Create key
          </Button>
        </div>

        {freshKey ? (
          <div className="flex flex-col gap-3 rounded-sm bg-canvas-soft p-4">
            <Eyebrow>Copy this now — it cannot be shown again</Eyebrow>
            <code className="break-all font-mono text-xs text-ink">{freshKey.key}</code>
            <CopyButton value={freshKey.key} />

            <div className="mt-1 border-t border-hairline pt-3">
              <p className="mb-2 text-xs font-medium text-ink">Embed snippet</p>
              <p className="mb-2 text-xs text-mute">
                Paste this into your site's HTML, just before the closing{" "}
                <code className="font-mono">&lt;/body&gt;</code> tag. The agent will
                appear automatically.
              </p>
              <code className="block break-all rounded-sm bg-canvas px-3 py-2 font-mono text-xs text-body">
                {`<script src="https://cdn.yourdomain.com/v1/widget.js" data-key="${freshKey.key}" async></script>`}
              </code>
              <p className="mt-1 text-xs text-mute">
                Replace <code className="font-mono">cdn.yourdomain.com</code> with your
                CDN host once the widget bundle is deployed. Until then, test your agent
                in the Playground on the My agent tab.
              </p>
              <CopyButton
                value={`<script src="https://cdn.yourdomain.com/v1/widget.js" data-key="${freshKey.key}" async></script>`}
              />
            </div>
          </div>
        ) : null}

        {!keys ? null : keys.length === 0 ? (
          <p className="text-sm text-mute">
            No keys yet. Create one above to put your agent on a website.
          </p>
        ) : (
          <ul className="flex flex-col gap-2">
            {keys.map((key) => (
              <li
                key={key.id}
                className="flex items-center justify-between rounded-sm bg-canvas-soft px-3 py-2"
              >
                <span className="text-sm text-ink">
                  {key.label}{" "}
                  <span className="font-mono text-xs text-mute">
                    sk_..._{key.prefix}
                  </span>
                </span>
                {key.usable ? (
                  <Button size="sm" variant="ghost" onClick={() => revoke(key.id)}>
                    Revoke
                  </Button>
                ) : (
                  <span className="text-xs text-mute">revoked</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}

function CopyButton({ value }: { value: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      size="sm"
      variant="secondary"
      className="self-start"
      onClick={async () => {
        await navigator.clipboard.writeText(value).catch(() => undefined);
        setCopied(true);
      }}
    >
      {copied ? "Copied" : "Copy key"}
    </Button>
  );
}
