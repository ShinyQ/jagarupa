import { FlaskConical, MessageSquarePlus, Plus, Users } from "lucide-react";

import { CardList, type CardListItem } from "./card-list";

const actions: CardListItem[] = [
  {
    id: "chat",
    href: "/chat",
    title: "Start a chat",
    description: "Talk to any agent with tools and file search",
    icon: MessageSquarePlus,
    tone: "brand",
  },
  {
    id: "playground",
    href: "/playground",
    title: "Open playground",
    description: "Try one-shot prompts against an agent",
    icon: FlaskConical,
    tone: "teal",
  },
  {
    id: "agent",
    href: "/agents/new",
    title: "Create an agent",
    description: "Define instructions, model and tools",
    icon: Plus,
    tone: "purple",
  },
  {
    id: "users",
    href: "/users",
    title: "Manage users",
    description: "Review people and their usage",
    icon: Users,
    tone: "orange",
  },
];

export function QuickActions() {
  return <CardList items={actions} />;
}
