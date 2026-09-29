import { CheckCircle2 } from "lucide-react";

import { EmptyState } from "@/components/ui/empty-state";

import { CardList, type CardListItem, CardListSkeleton } from "./card-list";

export function Recommendations({
  items,
  loading,
}: {
  items: CardListItem[];
  loading: boolean;
}) {
  if (loading) return <CardListSkeleton rows={3} />;
  if (items.length === 0) {
    return (
      <EmptyState
        size="sm"
        icon={CheckCircle2}
        title="You're all set"
        description="No recommendations right now. Check back later."
      />
    );
  }
  return <CardList items={items} />;
}
