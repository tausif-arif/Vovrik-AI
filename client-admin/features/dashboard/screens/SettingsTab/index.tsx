import { useState } from "react";
import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { TextField } from "../../../../shared/components/TextField";
import { TableShell, Th, Td, formatDate } from "../DashboardScreen";

export function SettingsTab({ dashboard }: { dashboard: any }) {
  const [activeSection, setActiveSection] = useState<"contacts" | "domains" | "team">("contacts");
  const [newDomain, setNewDomain] = useState("");
  
  // Contacts state
  const [whatsapp, setWhatsapp] = useState("");
  const [whatsappTemplate, setWhatsappTemplate] = useState("");

  const handleAddDomain = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDomain.trim()) return;
    try {
      await dashboard.domains.addDomain(newDomain.trim());
      setNewDomain("");
      dashboard.domains.refetch();
    } catch (err: any) {
      alert(err.message || "Failed to add domain");
    }
  };

  const handleRemoveDomain = async (id: string) => {
    try {
      await dashboard.domains.removeDomain(id);
      dashboard.domains.refetch();
    } catch (err: any) {
      alert(err.message || "Failed to remove domain");
    }
  };

  return (
    <div className="flex gap-8 h-[calc(100vh-8rem)]">
      {/* Settings Navigation */}
      <div className="w-64 flex-shrink-0 flex flex-col gap-2 border-r border-hairline pr-4">
        <h2 className="text-sm font-medium text-mute uppercase tracking-widest mb-2 px-3">Settings</h2>
        <button 
          className={`flex items-center rounded-sm px-3 py-2 text-sm transition-colors text-left ${
            activeSection === "contacts"
              ? "bg-canvas-soft text-ink font-medium"
              : "text-body hover:bg-canvas-soft hover:text-ink"
          }`}
          onClick={() => setActiveSection("contacts")}
        >
          Contacts
        </button>
        <button 
          className={`flex items-center rounded-sm px-3 py-2 text-sm transition-colors text-left ${
            activeSection === "domains"
              ? "bg-canvas-soft text-ink font-medium"
              : "text-body hover:bg-canvas-soft hover:text-ink"
          }`}
          onClick={() => setActiveSection("domains")}
        >
          Domains
        </button>
        <button 
          className={`flex items-center rounded-sm px-3 py-2 text-sm transition-colors text-left ${
            activeSection === "team"
              ? "bg-canvas-soft text-ink font-medium"
              : "text-body hover:bg-canvas-soft hover:text-ink"
          }`}
          onClick={() => setActiveSection("team")}
        >
          Team
        </button>
      </div>

      {/* Settings Content */}
      <div className="flex-1 overflow-y-auto">
        {activeSection === "contacts" && (
          <div className="max-w-2xl flex flex-col gap-6 animate-in fade-in">
            <div>
              <h1 className="text-2xl font-semibold text-ink">Contacts</h1>
              <p className="mt-1 text-body text-sm">Manage how customers can reach you.</p>
            </div>
            <Card className="flex flex-col gap-4">
              <h2 className="text-sm font-semibold text-ink border-b border-hairline pb-2">WhatsApp Integration</h2>
              <TextField 
                label="WhatsApp Number (with country code)" 
                type="tel" 
                placeholder="+1234567890" 
                value={whatsapp}
                onChange={(e) => setWhatsapp(e.target.value)}
              />
              <div className="flex flex-col gap-2">
                <label className="text-sm font-medium text-ink">Pre-filled Message Template</label>
                <textarea 
                  className="w-full rounded-md border border-hairline bg-canvas p-3 text-sm text-body focus:border-primary focus:outline-none"
                  rows={2}
                  value={whatsappTemplate}
                  onChange={(e) => setWhatsappTemplate(e.target.value)}
                  placeholder="Hi, I have a question about..."
                />
              </div>
              <Button onClick={() => alert("Contacts saved.")}>Save Contacts</Button>
            </Card>
          </div>
        )}

        {activeSection === "domains" && (
          <div className="max-w-2xl flex flex-col gap-6 animate-in fade-in">
            <div>
              <h1 className="text-2xl font-semibold text-ink">Authorized Domains</h1>
              <p className="mt-1 text-body text-sm">Whitelisting domains prevents other websites from embedding your widget.</p>
            </div>
            
            <form onSubmit={handleAddDomain} className="flex items-end gap-3">
              <div className="flex-1">
                <TextField 
                  label="New Domain" 
                  placeholder="e.g. example.com" 
                  value={newDomain}
                  onChange={(e) => setNewDomain(e.target.value)}
                />
              </div>
              <Button type="submit">Add Domain</Button>
            </form>

            <Card className="flex flex-col p-0 overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-canvas border-b border-hairline">
                  <tr>
                    <Th>Domain</Th>
                    <Th>Added</Th>
                    <Th>Actions</Th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  <TableShell data={dashboard.domains.data} loading={dashboard.domains.loading} error={dashboard.domains.error} empty="No domains authorized yet.">
                    {(rows: any[]) => rows.map((domain) => (
                      <tr key={domain.id} className="hover:bg-canvas-soft transition-colors">
                        <Td strong>{domain.origin}</Td>
                        <Td>{formatDate(domain.created_at)}</Td>
                        <Td>
                          <Button variant="danger" size="sm" onClick={() => handleRemoveDomain(domain.id)}>Remove</Button>
                        </Td>
                      </tr>
                    ))}
                  </TableShell>
                </tbody>
              </table>
            </Card>
          </div>
        )}

        {activeSection === "team" && (
          <div className="max-w-2xl flex flex-col gap-6 animate-in fade-in">
            <div>
              <h1 className="text-2xl font-semibold text-ink">Team Management</h1>
              <p className="mt-1 text-body text-sm">Invite members to manage your agent.</p>
            </div>
            <Card>
              <p className="text-body text-sm text-center py-8">Team management is not available in this demo.</p>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
