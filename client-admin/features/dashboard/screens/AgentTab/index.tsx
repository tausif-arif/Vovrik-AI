/**
 * Agent tab: the screen where a client actually creates and tunes their agent.
 *
 * This is the difference between a dashboard and a product. Everything else on this
 * page reports what already happened; this tab is where the client decides how their
 * agent behaves - what it is called, how it greets, what tone it uses, which chips it
 * offers, and how a visitor reaches a human (app.md L38, L82).
 *
 * Written as one form with a save button rather than a field-by-field autosave. Autosave
 * on a form this wide means a half-typed WhatsApp number can silently become the
 * tenant's contact action, and the client will not notice until a visitor gets a
 * broken button.
 */
"use client";

import { useEffect, useState } from "react";

import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { ApiError } from "../../../../shared/api/client";
import {
  fetchAgent,
  saveAgent,
  type AgentAction,
  type AgentConfig,
  type AgentSettings,
} from "../../api/dashboardApi";
import { HostedChat } from "../HostedChat";

const KINDS: { value: AgentAction["kind"]; label: string }[] = [
  { value: "link", label: "WhatsApp / web link" },
  { value: "phone", label: "Phone call" },
  { value: "email", label: "Email" },
  { value: "form", label: "Enquiry form" },
];

type Draft = {
  business_name: string;
  greeting: string;
  tone: string;
  chips: string;
  actions: AgentAction[];
};

function toDraft(config: AgentConfig): Draft {
  const s = config.settings;
  return {
    business_name: s.business_name ?? config.tenant_name,
    greeting: s.greeting ?? "",
    tone: s.tone ?? "",
    // Chips are stored as an array; edited as one-per-line because that is how people
    // paste a list from a spreadsheet.
    chips: (s.chips ?? []).map((chip: any) => typeof chip === "string" ? chip : chip.label).join("\n"),
    actions: s.actions ?? [],
  };
}

export function AgentTab({
  onSaved,
  hidePlayground = false,
  onlyPlayground = false,
}: {
  onSaved: () => void;
  hidePlayground?: boolean;
  onlyPlayground?: boolean;
}) {
  const [config, setConfig] = useState<AgentConfig | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "bad"; text: string } | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchAgent()
      .then((data) => {
        if (cancelled) return;
        setConfig(data);
        setDraft(toDraft(data));
      })
      .catch(() => {
        if (!cancelled) setMessage({ tone: "bad", text: "Could not load your agent." });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function save() {
    if (!draft) return;
    setSaving(true);
    setMessage(null);

    const payload: AgentSettings = {
      business_name: draft.business_name.trim(),
      greeting: draft.greeting.trim(),
      tone: draft.tone.trim(),
      chips: draft.chips
        .split("\n")
        .map((chip) => chip.trim())
        .filter(Boolean)
        .slice(0, 12)
        .map((label, idx) => ({ id: `c${idx}`, label, kind: "suggestion" })) as any,
      actions: draft.actions.filter((action) => action.label.trim() && action.value.trim()),
    };

    try {
      await saveAgent(payload);
      // Re-read so the checklist below reflects the server's view, not our guess.
      const fresh = await fetchAgent();
      setConfig(fresh);
      setDraft(toDraft(fresh));
      setMessage({ tone: "ok", text: "Agent saved." });
      onSaved();
    } catch (caught) {
      setMessage({
        tone: "bad",
        text: caught instanceof ApiError ? caught.message : "Could not save your agent.",
      });
    } finally {
      setSaving(false);
    }
  }

  if (!draft) {
    return <p className="text-sm text-mute">Loading your agent...</p>;
  }

  return (
    <div className="flex flex-col gap-6">
      {onlyPlayground ? (
        <HostedChat />
      ) : (
        <>
          {config && !config.ready ? (
        <Card soft className="flex flex-col gap-2">
          <Eyebrow>Finish setting up</Eyebrow>
          <ul className="flex flex-col gap-1 text-sm text-body">
            {config.missing.map((item) => (
              <li key={item}>• {item}</li>
            ))}
          </ul>
        </Card>
      ) : null}

      {message ? (
        <p
          className={
            message.tone === "ok" ? "text-sm text-ink" : "text-sm text-error-deep"
          }
        >
          {message.text}
        </p>
      ) : null}

      <Card className="flex flex-col gap-5">
        <Field
          label="Business name"
          hint="Shown in the widget header."
          value={draft.business_name}
          onChange={(business_name) => setDraft({ ...draft, business_name })}
        />
        <Field
          label="Greeting"
          hint="The first thing a visitor reads. Keep it to one invitation."
          value={draft.greeting}
          onChange={(greeting) => setDraft({ ...draft, greeting })}
        />
        <Field
          label="Tone and rules"
          hint="Plain instructions. e.g. 'Warm and concise. Never quote a price that is not in your knowledge base.'"
          value={draft.tone}
          multiline
          onChange={(tone) => setDraft({ ...draft, tone })}
        />
        <Field
          label="Starter chips"
          hint="One per line. These are the quick questions a visitor can tap."
          value={draft.chips}
          multiline
          onChange={(chips) => setDraft({ ...draft, chips })}
        />
      </Card>

      <Card className="flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-semibold text-ink">Contact actions</h2>
            <p className="text-sm text-mute">
              Buttons the agent offers when it cannot answer, so a visitor is never stuck.
            </p>
          </div>
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              setDraft({
                ...draft,
                actions: [
                  ...draft.actions,
                  { id: `a${draft.actions.length + 1}`, label: "", kind: "link", value: "" },
                ],
              })
            }
          >
            Add action
          </Button>
        </div>

        {draft.actions.length === 0 ? (
          <p className="text-sm text-mute">
            None yet. Without one, the agent has nowhere to send a visitor who needs a
            human.
          </p>
        ) : null}

        {draft.actions.map((action, index) => (
          <div key={action.id} className="flex flex-col gap-2 rounded-sm bg-canvas-soft p-3">
            <div className="flex flex-wrap items-center gap-2">
              <input
                className="h-9 min-w-40 flex-1 rounded-sm border border-hairline bg-canvas px-3 text-sm"
                placeholder="Button label, e.g. WhatsApp sales"
                value={action.label}
                onChange={(event) =>
                  setDraft(updateAction(draft, index, { label: event.target.value }))
                }
              />
              <select
                className="h-9 rounded-sm border border-hairline bg-canvas px-2 text-sm"
                value={action.kind}
                onChange={(event) =>
                  setDraft(
                    updateAction(draft, index, {
                      kind: event.target.value as AgentAction["kind"],
                    }),
                  )
                }
              >
                {KINDS.map((kind) => (
                  <option key={kind.value} value={kind.value}>
                    {kind.label}
                  </option>
                ))}
              </select>
              <Button
                size="sm"
                variant="ghost"
                onClick={() =>
                  setDraft({ ...draft, actions: draft.actions.filter((_, i) => i !== index) })
                }
              >
                Remove
              </Button>
            </div>
            <input
              className="h-9 rounded-sm border border-hairline bg-canvas px-3 text-sm"
              placeholder={
                action.kind === "phone"
                  ? "+852 0000 0000"
                  : action.kind === "email"
                    ? "sales@example.com"
                    : action.kind === "form"
                      ? "https://example.com/enquire"
                      : "https://wa.me/85200000000?text=Hi"
              }
              value={action.value}
              onChange={(event) =>
                setDraft(updateAction(draft, index, { value: event.target.value }))
              }
            />
          </div>
        ))}
      </Card>

      <div className="flex justify-end">
        <Button onClick={save} loading={saving}>
          Save agent
        </Button>
      </div>

      {/* The playground sits inside the agent tab rather than on a separate page so a
          client configures and tests in one pass. Save first, then test: the playground
          reads the saved config, so testing mid-edit tests yesterday's agent. */}
      {!hidePlayground && <HostedChat />}
        </>
      )}
    </div>
  );
}

function updateAction(
  draft: Draft,
  index: number,
  patch: Partial<AgentAction>,
): Draft {
  return {
    ...draft,
    actions: draft.actions.map((action, i) => (i === index ? { ...action, ...patch } : action)),
  };
}

function Field({
  label,
  hint,
  value,
  onChange,
  multiline = false,
}: {
  label: string;
  hint: string;
  value: string;
  onChange: (value: string) => void;
  multiline?: boolean;
}) {
  const shared =
    "w-full rounded-sm border border-hairline bg-canvas px-3 py-2 text-sm text-ink";
  return (
    <label className="flex flex-col gap-1">
      <span className="text-sm font-medium text-ink">{label}</span>
      {multiline ? (
        <textarea
          className={`${shared} min-h-24`}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : (
        <input
          className={shared}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
      <span className="text-xs text-mute">{hint}</span>
    </label>
  );
}
