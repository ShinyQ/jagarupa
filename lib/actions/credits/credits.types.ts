export type CreditEntry = {
  entryType: "grant" | "reserve" | "settle" | "refund" | "adjust";
  amount: number;
  runId?: string | null;
  reason?: string;
  createdAt: string;
};

export type CreditSummary = {
  available: number;
  reserved: number;
  recent: CreditEntry[];
};
