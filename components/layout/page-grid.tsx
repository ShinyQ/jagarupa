import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/utils";

/*
  Page grid for seller task pages (server component, no client JS).

    <PageContainer>
      <PageHeader title="..." />
      <PageGrid variant="8-4">
        <PageGridMain>{task content}</PageGridMain>
        <PageGridAside sticky>{preview, summary, examples}</PageGridAside>
      </PageGrid>
    </PageContainer>

  Variants (12-column grid from lg, so columns line up with other 12-col
  rows such as the Home hub):
    "8-4"     main 8 + aside 4: wizards and forms with a live preview or
              summary rail (Studio, Planner wizard, Upload).
    "7-5"     main 7 + aside 5: media-led pages where the rail is a working
              panel (Result, Asset detail, Account).
    "single"  one column; an aside, if present, stacks under the main.

  Below lg every variant is one column and the aside stacks under the main.
  `PageGridAside sticky` pins the aside at top-6 from lg (the seller shell
  scrolls the document, so sticky works against the viewport). Keep sticky
  asides shorter than the viewport. `hideOnMobile` drops the aside below lg
  (use it only for rails that duplicate content shown elsewhere on phones).
*/
export type PageGridVariant = "8-4" | "7-5" | "single";

const gridCols: Record<PageGridVariant, string> = {
  "8-4":
    "lg:grid-cols-12 lg:*:data-[slot=page-grid-main]:col-span-8 lg:*:data-[slot=page-grid-aside]:col-span-4",
  "7-5":
    "lg:grid-cols-12 lg:*:data-[slot=page-grid-main]:col-span-7 lg:*:data-[slot=page-grid-aside]:col-span-5",
  single: "",
};

export type PageGridProps = HTMLAttributes<HTMLDivElement> & {
  variant?: PageGridVariant;
  children: ReactNode;
};

export function PageGrid({
  variant = "8-4",
  className,
  children,
  ...props
}: PageGridProps) {
  return (
    <div
      data-slot="page-grid"
      data-variant={variant}
      className={cn(
        "grid grid-cols-1 items-start gap-6 lg:gap-8",
        gridCols[variant],
        className,
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export type PageGridMainProps = HTMLAttributes<HTMLDivElement> & {
  children: ReactNode;
};

export function PageGridMain({
  className,
  children,
  ...props
}: PageGridMainProps) {
  return (
    <div
      data-slot="page-grid-main"
      className={cn("flex min-w-0 flex-col gap-6", className)}
      {...props}
    >
      {children}
    </div>
  );
}

export type PageGridAsideProps = HTMLAttributes<HTMLElement> & {
  /** Pin the aside at top-6 from lg. */
  sticky?: boolean;
  /** Hide the aside below lg. */
  hideOnMobile?: boolean;
  children: ReactNode;
};

export function PageGridAside({
  sticky = false,
  hideOnMobile = false,
  className,
  children,
  ...props
}: PageGridAsideProps) {
  return (
    <aside
      data-slot="page-grid-aside"
      className={cn(
        "flex min-w-0 flex-col gap-4",
        sticky && "lg:sticky lg:top-6",
        hideOnMobile && "hidden lg:flex",
        className,
      )}
      {...props}
    >
      {children}
    </aside>
  );
}
