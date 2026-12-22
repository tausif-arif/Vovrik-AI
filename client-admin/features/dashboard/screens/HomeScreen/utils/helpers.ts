export function generateEmbedSnippet(origin?: string): string {
  const host = origin || (typeof window !== "undefined" ? window.location.origin : "https://vovrik.com");
  return `<script src="${host}/widget.js" data-agent-id="live" async></script>`;
}

export function formatRelativeTime(dateString?: string): string {
  if (!dateString) return "just now";
  const date = new Date(dateString);
  const now = new Date();
  const diffMinutes = Math.floor((now.getTime() - date.getTime()) / 60000);
  if (diffMinutes < 1) return "just now";
  if (diffMinutes < 60) return `${diffMinutes}m ago`;
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  return date.toLocaleDateString();
}
