import { useState, useEffect } from "react";
import { Button, Card } from "../../../../shared/components/Button";
import { TextField } from "../../../../shared/components/TextField";
import { HostedChat } from "../HostedChat";
import { useDebounce } from "../../../../shared/hooks/useDebounce";
import { saveAgent } from "../../api/dashboardApi";
import { useRef } from "react";

export function DesignTab({ dashboard }: { dashboard: any }) {
  const [settings, setSettings] = useState(dashboard.agent.data?.settings || {});
  const [saving, setSaving] = useState(false);
  const debouncedSettings = useDebounce(settings, 1000);
  const isInitialMount = useRef(true);

  useEffect(() => {
    if (dashboard.agent.data?.settings) {
      setSettings(dashboard.agent.data.settings);
    }
  }, [dashboard.agent.data]);

  useEffect(() => {
    if (isInitialMount.current) {
      isInitialMount.current = false;
      return;
    }
    
    // Only save if it differs from the original (basic check)
    if (JSON.stringify(debouncedSettings) !== JSON.stringify(dashboard.agent.data?.settings)) {
      setSaving(true);
      saveAgent(debouncedSettings)
        .then(() => dashboard.agent.refetch())
        .catch((err) => console.error("Failed to autosave design", err))
        .finally(() => setSaving(false));
    }
  }, [debouncedSettings, dashboard.agent]);

  return (
    <div className="flex gap-6 h-[calc(100vh-8rem)]">
      {/* Controls Left */}
      <div className="w-1/2 flex flex-col gap-6 overflow-y-auto pr-2 pb-16">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-semibold text-ink">Design & Content</h1>
          {saving && <span className="text-sm text-mute">Saving...</span>}
        </div>

        <div id="identity-card" className="transition-all duration-300">
          <Card className="flex flex-col gap-4">
            <h2 className="text-sm font-semibold text-ink border-b border-hairline pb-2">Identity</h2>
            <TextField 
              label="Agent Name" 
              value={settings.business_name || ""} 
              onChange={(e) => setSettings({ ...settings, business_name: e.target.value })}
            />
            <TextField 
              label="Brand Color (Hex)" 
              value={settings.brand_color || ""} 
              onChange={(e) => setSettings({ ...settings, brand_color: e.target.value })}
            />
          </Card>
        </div>

        <div id="blocks-card" className="transition-all duration-300">
          <Card className="flex flex-col gap-4">
            <h2 className="text-sm font-semibold text-ink border-b border-hairline pb-2">Home Screen Blocks</h2>
            <p className="text-xs text-mute">Drag to reorder or toggle visibility.</p>
            <div className="flex flex-col gap-2">
              {(settings.blocks || [
                { id: "hero", enabled: true, type: "hero" },
                { id: "ask", enabled: true, type: "ask_anything" },
                { id: "quick", enabled: true, type: "quick_actions" }
              ]).map((block: any, idx: number) => (
                <div key={block.id || idx} className="flex items-center justify-between p-2 border border-hairline rounded bg-canvas-soft">
                  <div className="flex items-center gap-3">
                    <span className="text-mute cursor-move text-lg">☰</span>
                    <span className="text-sm text-ink capitalize font-medium">{block.type.replace('_', ' ')}</span>
                  </div>
                  <label className="flex items-center gap-2 cursor-pointer">
                    <span className="text-xs text-mute">{block.enabled ? "Visible" : "Hidden"}</span>
                    <input 
                      type="checkbox" 
                      className="accent-primary w-4 h-4"
                      checked={block.enabled}
                      onChange={(e) => {
                        const newBlocks = [...(settings.blocks || [
                          { id: "hero", enabled: true, type: "hero" },
                          { id: "ask", enabled: true, type: "ask_anything" },
                          { id: "quick", enabled: true, type: "quick_actions" }
                        ])];
                        newBlocks[idx] = { ...newBlocks[idx], enabled: e.target.checked };
                        setSettings({ ...settings, blocks: newBlocks });
                      }}
                    />
                  </label>
                </div>
              ))}
            </div>
          </Card>
        </div>

        <div id="greeting-card" className="transition-all duration-300">
          <Card className="flex flex-col gap-4">
            <h2 className="text-sm font-semibold text-ink border-b border-hairline pb-2">Greeting & Tone</h2>
            <div className="flex flex-col gap-2">
              <div className="flex justify-between items-center">
                <label className="text-sm font-medium text-ink">Welcome Message</label>
                <button className="text-xs text-primary hover:underline flex items-center gap-1" onClick={() => setSettings({ ...settings, greeting: "Hi there! I'm the AI assistant. How can I help you today?" })}>
                  <span>✨</span> Suggest with AI
                </button>
              </div>
              <textarea 
                className="w-full rounded-md border border-hairline bg-canvas p-3 text-sm text-body focus:border-primary focus:outline-none"
                rows={3}
                value={settings.greeting || ""}
                onChange={(e) => setSettings({ ...settings, greeting: e.target.value })}
              />
            </div>
            <TextField 
              label="Agent Tone" 
              value={settings.tone || ""} 
              onChange={(e) => setSettings({ ...settings, tone: e.target.value })}
              placeholder="e.g. Friendly and professional"
            />
            <TextField 
              label="Input Placeholder" 
              value={settings.placeholder || ""} 
              onChange={(e) => setSettings({ ...settings, placeholder: e.target.value })}
              placeholder="Ask a question..."
            />
          </Card>
        </div>

        <div id="chips-card" className="transition-all duration-300">
          <Card className="flex flex-col gap-4">
            <div className="flex justify-between items-center border-b border-hairline pb-2">
              <h2 className="text-sm font-semibold text-ink">Quick Actions (Chips)</h2>
              <button className="text-xs text-primary hover:underline flex items-center gap-1" onClick={() => setSettings({ ...settings, chips: ["Book a meeting", "View pricing", "Contact sales"] })}>
                <span>✨</span> Suggest with AI
              </button>
            </div>
            {settings.chips?.map((chip: any, idx: number) => (
              <div key={idx} className="flex gap-2">
                <TextField 
                  label={`Option ${idx + 1}`}
                  value={typeof chip === 'string' ? chip : chip.label || ''} 
                  onChange={(e) => {
                    const newChips = [...(settings.chips || [])];
                    if (typeof newChips[idx] === 'string') {
                      newChips[idx] = e.target.value;
                    } else {
                      newChips[idx] = { ...newChips[idx], label: e.target.value };
                    }
                    setSettings({ ...settings, chips: newChips });
                  }} 
                />
                <Button 
                  variant="secondary" 
                  onClick={() => {
                    const newChips = [...(settings.chips || [])];
                    newChips.splice(idx, 1);
                    setSettings({ ...settings, chips: newChips });
                  }}
                >
                  Remove
                </Button>
              </div>
            ))}
            <Button 
              variant="secondary" 
              onClick={() => {
                setSettings({ ...settings, chips: [...(settings.chips || []), "New Option"] });
              }}
            >
              + Add Action
            </Button>
          </Card>
        </div>
      </div>

      {/* Live Preview Right */}
      <div className="w-1/2 flex flex-col h-full bg-canvas rounded-lg border border-hairline overflow-hidden relative shadow-level-2">
        <div className="bg-canvas-soft border-b border-hairline p-3 flex justify-center text-xs font-medium text-mute tracking-widest uppercase">
          Live Preview
        </div>
        <div className="flex-1 bg-canvas relative overflow-hidden">
           {/* We inject the real HostedChat widget but with live settings if possible, or just the regular one */}
           <div className="absolute inset-4 rounded-xl border border-hairline overflow-hidden shadow-level-3">
             <HostedChat 
               variant="inline" 
               previewSettings={debouncedSettings}
               onPreviewClick={(el) => {
                 const node = document.getElementById(`${el}-card`);
                 if (node) {
                   node.scrollIntoView({ behavior: 'smooth', block: 'center' });
                   node.classList.add('ring-2', 'ring-primary', 'shadow-level-4');
                   setTimeout(() => {
                     node.classList.remove('ring-2', 'ring-primary', 'shadow-level-4');
                   }, 1000);
                 }
               }}
             />
           </div>
        </div>
      </div>
    </div>
  );
}
