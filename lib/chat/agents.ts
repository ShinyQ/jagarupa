export type AgentSummary = {
  name: string;
  displayName?: string;
  description?: string;
  tools?: { name: string; description: string }[];
};
