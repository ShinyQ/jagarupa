import NextLink from "next/link";

import { Bot, FlaskConical, LayoutDashboard } from "lucide-react";

import { Button } from "@/components/ui/button";
import { APP_CONFIG } from "@/lib/config/constants";

/**
 * Flat brand-tinted welcome banner (Azure portal style). Tone fg on tone bg is
 * an AA pair in both themes; no gradients, glows or motion.
 */
export function WelcomeCard({ heading }: { heading: string }) {
  return (
    <section
      aria-labelledby="home-welcome-title"
      className="rounded-lg border border-neutral-stroke2 bg-tone-brand-bg p-5 sm:p-6"
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
        <div
          aria-hidden
          className="flex size-14 shrink-0 items-center justify-center rounded-full border border-border bg-card text-primary"
        >
          <LayoutDashboard className="size-7" strokeWidth={1.5} />
        </div>
        <div className="min-w-0 flex-1">
          <h2
            id="home-welcome-title"
            className="text-title3 font-semibold text-tone-brand-fg"
          >
            {heading}
          </h2>
          <p className="mt-1 max-w-2xl text-body text-neutral-fg2">
            Welcome to {APP_CONFIG.name}. Chat with your agents, try prompts in
            the playground and keep an eye on usage, cost and reliability from
            one place.
          </p>
        </div>
        <div className="flex shrink-0 flex-wrap gap-2">
          <Button asChild>
            <NextLink href="/agents">
              <Bot aria-hidden />
              Explore agents
            </NextLink>
          </Button>
          <Button asChild variant="outline">
            <NextLink href="/playground">
              <FlaskConical aria-hidden />
              Open playground
            </NextLink>
          </Button>
        </div>
      </div>
    </section>
  );
}
