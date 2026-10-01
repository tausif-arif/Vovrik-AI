/**
 * ImportWizard — 3-step CSV/XLSX import flow.
 *
 * Step 1: Client uploads a file. Backend parses it and returns a proposed column
 *         mapping (LLM-assisted). Nothing is written yet.
 * Step 2: Client reviews the mapping. Each column shows a dropdown to pick which
 *         field it maps to (name, price, tags, etc.). Client corrects any mistakes
 *         and clicks "Preview import".
 * Step 3: Client sees exact counts (items to create, update, skip with reasons)
 *         and confirms. Backend writes the rows and indexes them.
 */
"use client";

import { useRef, useState } from "react";

import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import {
  confirmImport,
  previewImport,
  uploadImportFile,
  type ImportField,
  type ImportMapping,
  type ImportPreview,
  type ImportResult,
  type UploadResponse,
} from "../../api/dashboardApi";

type Props = {
  onDone: () => void;
  onCancel: () => void;
};

type Step = "upload" | "mapping" | "preview" | "done";

export function ImportWizard({ onDone, onCancel }: Props) {
  const [step, setStep] = useState<Step>("upload");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Upload state
  const fileRef = useRef<HTMLInputElement>(null);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);

  // Mapping state (client-editable)
  const [mapping, setMapping] = useState<ImportMapping | null>(null);

  // Preview state
  const [preview, setPreview] = useState<ImportPreview | null>(null);

  // Final result
  const [result, setResult] = useState<ImportResult | null>(null);

  async function handleUpload() {
    const file = fileRef.current?.files?.[0];
    if (!file) { setError("Choose a file first."); return; }
    setBusy(true);
    setError(null);
    try {
      const res = await uploadImportFile(file);
      setUploadResult(res);
      setMapping(res.mapping);
      setStep("mapping");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handlePreview() {
    if (!uploadResult || !mapping) return;
    setBusy(true);
    setError(null);
    try {
      const res = await previewImport(uploadResult.job_id, mapping);
      setPreview(res);
      setStep("preview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview failed.");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm() {
    if (!uploadResult) return;
    setBusy(true);
    setError(null);
    try {
      const res = await confirmImport(uploadResult.job_id);
      setResult(res);
      setStep("done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed.");
    } finally {
      setBusy(false);
    }
  }

  function updateColumnField(column: string, field: string) {
    if (!mapping) return;
    setMapping({
      ...mapping,
      columns: {
        ...mapping.columns,
        [column]: { ...mapping.columns[column], field },
      },
    });
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <Card className="flex w-full max-w-2xl flex-col gap-5 shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div>
            <Eyebrow>Import catalog</Eyebrow>
            <h2 className="text-base font-semibold text-ink">
              {step === "upload" && "Upload your spreadsheet"}
              {step === "mapping" && "Review column mapping"}
              {step === "preview" && "Confirm import"}
              {step === "done" && "Import complete"}
            </h2>
          </div>
          <StepIndicator step={step} />
        </div>

        {error ? (
          <p className="rounded-sm bg-error-soft px-3 py-2 text-sm text-error-deep">
            {error}
          </p>
        ) : null}

        {/* Step 1: Upload */}
        {step === "upload" ? (
          <div className="flex flex-col gap-4">
            <p className="text-sm text-mute">
              Upload a CSV or Excel file with your catalog items. The assistant
              will propose which column maps to which field — you review before
              anything is saved.
            </p>
            <input
              ref={fileRef}
              type="file"
              accept=".csv,.tsv,.xlsx,.xls"
              className="block w-full rounded-sm border border-hairline bg-canvas px-3 py-2 text-sm text-body file:mr-3 file:rounded-sm file:border-0 file:bg-canvas-soft file:px-3 file:py-1 file:text-sm file:text-ink"
            />
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={onCancel}>Cancel</Button>
              <Button onClick={handleUpload} loading={busy}>Upload and analyse</Button>
            </div>
          </div>
        ) : null}

        {/* Step 2: Mapping */}
        {step === "mapping" && uploadResult && mapping ? (
          <div className="flex flex-col gap-4">
            <div className="rounded-sm bg-canvas-soft px-4 py-3 text-sm text-body">
              {uploadResult.total_rows} rows detected in{" "}
              <span className="font-medium text-ink">{uploadResult.entity_type || "items"}</span>.
              Review how each column maps to a field and correct anything the assistant got wrong.
            </div>

            {uploadResult.warnings.length > 0 ? (
              <ul className="flex flex-col gap-1">
                {uploadResult.warnings.map((w, i) => (
                  <li key={i} className="text-xs text-warning-deep">⚠ {w}</li>
                ))}
              </ul>
            ) : null}

            <div className="max-h-80 overflow-y-auto rounded-sm border border-hairline">
              <table className="w-full text-sm">
                <thead className="sticky top-0 bg-canvas-soft">
                  <tr>
                    <Th>Your column</Th>
                    <Th>Maps to field</Th>
                    <Th>Sample value</Th>
                  </tr>
                </thead>
                <tbody>
                  {uploadResult.headers.map((col) => {
                    const entry = mapping.columns[col];
                    const sample = uploadResult.sample_rows[0]?.[col] ?? "";
                    return (
                      <tr key={col} className="border-t border-hairline">
                        <td className="px-3 py-2 font-mono text-xs text-ink">{col}</td>
                        <td className="px-3 py-2">
                          <FieldSelect
                            value={entry?.field ?? "ignore"}
                            fields={uploadResult.importable_fields}
                            onChange={(field) => updateColumnField(col, field)}
                          />
                        </td>
                        <td className="max-w-[180px] truncate px-3 py-2 text-xs text-mute">
                          {sample}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={onCancel}>Cancel</Button>
              <Button onClick={handlePreview} loading={busy}>Preview import</Button>
            </div>
          </div>
        ) : null}

        {/* Step 3: Preview / Confirm */}
        {step === "preview" && preview ? (
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-3 gap-3">
              <StatBox label="To create" value={preview.created_estimate} />
              <StatBox label="To update" value={preview.updated_estimate} />
              <StatBox
                label="Skipped"
                value={preview.rejected.length}
                warn={preview.rejected.length > 0}
              />
            </div>

            {preview.warnings.length > 0 ? (
              <ul className="flex flex-col gap-1">
                {preview.warnings.map((w, i) => (
                  <li key={i} className="text-xs text-warning-deep">⚠ {w}</li>
                ))}
              </ul>
            ) : null}

            {preview.rejected.length > 0 ? (
              <div className="rounded-sm border border-hairline">
                <p className="border-b border-hairline px-3 py-2 text-xs font-medium text-mute">
                  Rows that will be skipped (first {preview.rejected.length})
                </p>
                <ul className="divide-y divide-hairline">
                  {preview.rejected.slice(0, 5).map((r, i) => (
                    <li key={i} className="px-3 py-1.5 text-xs text-body">
                      Line {r.line}: {r.reason}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setStep("mapping")}>
                Back
              </Button>
              <Button variant="ghost" onClick={onCancel}>Cancel</Button>
              <Button onClick={handleConfirm} loading={busy}>
                Confirm — import {preview.created_estimate + preview.updated_estimate} items
              </Button>
            </div>
          </div>
        ) : null}

        {/* Done */}
        {step === "done" && result ? (
          <div className="flex flex-col gap-4">
            <div className="grid grid-cols-3 gap-3">
              <StatBox label="Created" value={result.created} />
              <StatBox label="Updated" value={result.updated} />
              <StatBox label="Skipped" value={result.rejected} warn={result.rejected > 0} />
            </div>

            {result.warnings.length > 0 ? (
              <ul className="flex flex-col gap-1">
                {result.warnings.map((w, i) => (
                  <li key={i} className="text-xs text-warning-deep">⚠ {w}</li>
                ))}
              </ul>
            ) : null}

            {result.searchable ? (
              <p className="text-sm text-ink">
                ✓ Items are indexed and your agent can search them immediately.
              </p>
            ) : (
              <p className="text-sm text-warning-deep">
                Items are saved but not yet indexed for semantic search. The agent
                will match them by keywords until indexing completes.
              </p>
            )}

            <div className="flex justify-end">
              <Button onClick={onDone}>Done</Button>
            </div>
          </div>
        ) : null}
      </Card>
    </div>
  );
}

function FieldSelect({
  value,
  fields,
  onChange,
}: {
  value: string;
  fields: ImportField[];
  onChange: (field: string) => void;
}) {
  return (
    <select
      className="h-8 w-full rounded-sm border border-hairline bg-canvas px-2 text-xs"
      value={value}
      onChange={(e) => onChange(e.target.value)}
    >
      <option value="ignore">— ignore —</option>
      {fields.map((f) => (
        <option key={f.field} value={f.field}>
          {f.label}
        </option>
      ))}
    </select>
  );
}

function StatBox({
  label,
  value,
  warn = false,
}: {
  label: string;
  value: number;
  warn?: boolean;
}) {
  return (
    <div className="flex flex-col items-center rounded-sm bg-canvas-soft p-3 text-center">
      <span className={`text-2xl font-semibold ${warn && value > 0 ? "text-warning-deep" : "text-ink"}`}>
        {value}
      </span>
      <span className="text-xs text-mute">{label}</span>
    </div>
  );
}

function StepIndicator({ step }: { step: Step }) {
  const steps: { id: Step; label: string }[] = [
    { id: "upload", label: "Upload" },
    { id: "mapping", label: "Mapping" },
    { id: "preview", label: "Preview" },
    { id: "done", label: "Done" },
  ];
  const current = steps.findIndex((s) => s.id === step);
  return (
    <div className="flex items-center gap-1">
      {steps.map((s, i) => (
        <div key={s.id} className="flex items-center gap-1">
          <span
            className={`h-5 w-5 rounded-full text-center text-xs leading-5 ${
              i < current
                ? "bg-link-deep text-canvas"
                : i === current
                  ? "bg-ink text-canvas"
                  : "bg-canvas-soft text-mute"
            }`}
          >
            {i < current ? "✓" : i + 1}
          </span>
          {i < steps.length - 1 ? (
            <span className="h-px w-3 bg-hairline" />
          ) : null}
        </div>
      ))}
    </div>
  );
}

function Th({ children }: { children: React.ReactNode }) {
  return (
    <th className="px-3 py-2 text-left text-xs font-normal uppercase tracking-wide text-mute">
      {children}
    </th>
  );
}
