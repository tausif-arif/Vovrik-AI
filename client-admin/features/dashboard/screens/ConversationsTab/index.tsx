import { useState, useEffect } from "react";
import { Button, Card, Eyebrow } from "../../../../shared/components/Button";
import { TableShell, Th, Td, formatDate } from "../DashboardScreen";
import { fetchMessages, Message, uploadDocument } from "../../api/dashboardApi";

export function ConversationsTab({ dashboard }: { dashboard: any }) {
  const [filter, setFilter] = useState<"all" | "leads" | "feedback">("all");
  const [selectedConvoId, setSelectedConvoId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[] | null>(null);
  const [loadingMsg, setLoadingMsg] = useState(false);
  
  // "Improve this answer" state
  const [improvingMsg, setImprovingMsg] = useState<Message | null>(null);
  const [newFact, setNewFact] = useState("");
  const [savingFact, setSavingFact] = useState(false);

  useEffect(() => {
    if (!selectedConvoId) {
      setMessages(null);
      setImprovingMsg(null);
      return;
    }
    setLoadingMsg(true);
    fetchMessages(selectedConvoId)
      .then(setMessages)
      .catch(console.error)
      .finally(() => setLoadingMsg(false));
  }, [selectedConvoId]);

  const handleImprove = (msg: Message) => {
    setImprovingMsg(msg);
    setNewFact("");
  };

  const submitFact = async () => {
    if (!newFact.trim()) return;
    setSavingFact(true);
    try {
      await uploadDocument(`Fact for: ${improvingMsg?.content.substring(0, 30)}...`, newFact.trim());
      alert("Fact saved to knowledge base! The agent will use this in the future.");
      setImprovingMsg(null);
      dashboard.knowledge.refetch(); // refresh knowledge
    } catch (e: any) {
      alert(e.message || "Failed to save fact");
    } finally {
      setSavingFact(false);
    }
  };

  return (
    <div className="flex flex-col gap-6 h-full">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-ink">Inbox</h1>
        <div className="flex bg-canvas-soft border border-hairline rounded-md p-1 gap-1">
          <button 
            className={`px-3 py-1.5 text-sm font-medium rounded-sm transition-colors ${filter === "all" ? "bg-canvas text-ink shadow-sm" : "text-mute hover:text-ink"}`}
            onClick={() => { setFilter("all"); setSelectedConvoId(null); }}
          >
            All Conversations
          </button>
          <button 
            className={`px-3 py-1.5 text-sm font-medium rounded-sm transition-colors ${filter === "leads" ? "bg-canvas text-ink shadow-sm" : "text-mute hover:text-ink"}`}
            onClick={() => { setFilter("leads"); setSelectedConvoId(null); }}
          >
            Leads {dashboard.leads.data?.length ? `(${dashboard.leads.data.length})` : ""}
          </button>
          <button 
            className={`px-3 py-1.5 text-sm font-medium rounded-sm transition-colors ${filter === "feedback" ? "bg-canvas text-ink shadow-sm" : "text-mute hover:text-ink"}`}
            onClick={() => { setFilter("feedback"); setSelectedConvoId(null); }}
          >
            Low Rated {dashboard.feedback.data?.length ? `(${dashboard.feedback.data.length})` : ""}
          </button>
        </div>
      </div>

      <div className="flex gap-4 flex-1 h-[calc(100vh-12rem)]">
        {/* Left Side: List */}
        <Card className={`flex-col p-0 overflow-hidden ${selectedConvoId ? 'w-1/3' : 'w-full'} transition-all duration-300 flex`}>
          <div className="overflow-auto flex-1">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-canvas border-b border-hairline z-10">
                <tr>
                  {filter === "all" && (
                    <>
                      <Th>Visitor</Th>
                      <Th>Last Activity</Th>
                    </>
                  )}
                  {filter === "leads" && (
                    <>
                      <Th>Contact</Th>
                      <Th>Date</Th>
                    </>
                  )}
                  {filter === "feedback" && (
                    <>
                      <Th>Rating</Th>
                      <Th>Comment</Th>
                    </>
                  )}
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {filter === "all" && (
                  <TableShell data={dashboard.conversations.data} loading={dashboard.conversations.loading} error={dashboard.conversations.error} empty="No conversations found.">
                    {(rows: any[]) => rows.map((row) => (
                      <tr 
                        key={row.id} 
                        onClick={() => setSelectedConvoId(row.id)}
                        className={`hover:bg-canvas-soft transition-colors cursor-pointer group ${selectedConvoId === row.id ? 'bg-canvas-soft-2' : ''}`}
                      >
                        <Td mono>{row.visitor || "Anonymous"}</Td>
                        <Td>{row.last_activity_at ? formatDate(row.last_activity_at) : formatDate(row.created_at)}</Td>
                      </tr>
                    ))}
                  </TableShell>
                )}

                {filter === "leads" && (
                  <TableShell data={dashboard.leads.data} loading={dashboard.leads.loading} error={dashboard.leads.error} empty="No leads found.">
                    {(rows: any[]) => rows.map((row) => (
                      <tr 
                        key={row.id} 
                        onClick={() => setSelectedConvoId(row.id)}
                        className={`hover:bg-canvas-soft transition-colors cursor-pointer group ${selectedConvoId === row.id ? 'bg-canvas-soft-2' : ''}`}
                      >
                        <Td strong>{row.contact_name || row.contact_email || row.contact_phone}</Td>
                        <Td>{formatDate(row.created_at)}</Td>
                      </tr>
                    ))}
                  </TableShell>
                )}

                {filter === "feedback" && (
                  <TableShell data={dashboard.feedback.data} loading={dashboard.feedback.loading} error={dashboard.feedback.error} empty="No feedback found.">
                    {(rows: any[]) => rows.map((row) => (
                      <tr 
                        key={row.id} 
                        onClick={() => setSelectedConvoId(row.id)}
                        className={`hover:bg-canvas-soft transition-colors cursor-pointer group ${selectedConvoId === row.id ? 'bg-canvas-soft-2' : ''}`}
                      >
                        <Td>
                          <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${row.rating && row.rating <= 3 ? "bg-error-soft text-error-deep" : "bg-success-soft text-success-deep"}`}>
                            {row.rating ? `${row.rating}/5` : "N/A"}
                          </span>
                        </Td>
                        <Td>{row.comment || <span className="text-mute italic">No comment</span>}</Td>
                      </tr>
                    ))}
                  </TableShell>
                )}
              </tbody>
            </table>
          </div>
        </Card>

        {/* Right Side: Chat Viewer & Improve Answer Panel */}
        {selectedConvoId && (
          <div className="flex-1 flex gap-4 h-full animate-in fade-in slide-in-from-right-4 duration-300">
            <Card className={`flex flex-col p-0 overflow-hidden ${improvingMsg ? 'w-2/3' : 'w-full'} transition-all`}>
              <div className="border-b border-hairline p-4 flex justify-between items-center bg-canvas">
                <h3 className="font-semibold text-ink">Conversation History</h3>
                <Button variant="ghost" size="sm" onClick={() => { setSelectedConvoId(null); setImprovingMsg(null); }}>Close</Button>
              </div>
              <div className="flex-1 overflow-auto p-4 flex flex-col gap-4">
                {loadingMsg ? (
                  <p className="text-sm text-mute">Loading messages...</p>
                ) : !messages?.length ? (
                  <p className="text-sm text-mute">No messages found.</p>
                ) : (
                  messages.map((msg) => (
                    <div key={msg.seq} className={`flex flex-col max-w-[80%] gap-1 ${msg.role === 'user' ? 'self-end items-end' : 'self-start items-start'}`}>
                      <div className={`p-3 rounded-lg text-sm ${msg.role === 'user' ? 'bg-primary text-canvas' : 'bg-canvas-soft border border-hairline text-ink'}`}>
                        {msg.content}
                      </div>
                      {msg.role === 'assistant' && (
                        <button 
                          className="text-xs text-primary hover:underline opacity-50 hover:opacity-100"
                          onClick={() => handleImprove(msg)}
                        >
                          Improve this answer
                        </button>
                      )}
                    </div>
                  ))
                )}
              </div>
            </Card>

            {/* Improve this Answer Side Panel */}
            {improvingMsg && (
              <Card className="w-1/3 flex flex-col p-4 gap-4 bg-canvas-soft-2 border-primary border-l-4 animate-in fade-in slide-in-from-right-4">
                <div className="flex justify-between items-center">
                  <h3 className="font-semibold text-ink">Improve Answer</h3>
                  <button onClick={() => setImprovingMsg(null)} className="text-mute hover:text-ink text-sm">✕</button>
                </div>
                <div>
                  <p className="text-xs text-mute uppercase tracking-widest font-semibold mb-1">Agent said:</p>
                  <p className="text-sm text-ink bg-canvas border border-hairline p-2 rounded italic line-clamp-3">"{improvingMsg.content}"</p>
                </div>
                <div className="flex flex-col gap-2 flex-1">
                  <label className="text-sm font-medium text-ink">Add missing fact / instructions</label>
                  <textarea 
                    className="w-full flex-1 rounded-md border border-hairline bg-canvas p-3 text-sm text-body focus:border-primary focus:outline-none"
                    placeholder="Provide the correct information so the agent learns it for next time..."
                    value={newFact}
                    onChange={(e) => setNewFact(e.target.value)}
                  />
                </div>
                <div className="flex flex-col gap-2 mt-auto">
                  <Button loading={savingFact} onClick={submitFact} className="w-full">Save to Knowledge</Button>
                  <Button variant="secondary" className="w-full">Re-test now</Button>
                </div>
              </Card>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
