import type { ReactNode } from "react";

import { Check, X } from "lucide-react";
import { useTranslations } from "next-intl";

import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

export type ExamplePhoto = { id: string; src: string; alt: string };

const DO_CAPTIONS = ["sharp", "light", "frame"] as const;

/** Flat jar-on-a-table drawing used when the library has no photo to show. */
function JarDrawing({ variant }: { variant: "good" | "blurry" | "dark" }) {
  const filterId = "jr-example-blur";
  return (
    <svg
      viewBox="0 0 120 120"
      aria-hidden
      className="block size-full"
      preserveAspectRatio="xMidYMid slice"
    >
      {variant === "blurry" ? (
        <defs>
          <filter id={filterId} x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="3.2" />
          </filter>
        </defs>
      ) : null}
      <rect width="120" height="120" fill="#F4EEE8" />
      <g filter={variant === "blurry" ? `url(#${filterId})` : undefined}>
        <rect y="80" width="120" height="40" fill="#DCD3C2" />
        <rect x="44" y="30" width="32" height="9" rx="1.5" fill="#2E2723" />
        <rect x="41" y="38" width="38" height="46" rx="4" fill="#B3261E" />
        <rect x="47" y="50" width="26" height="18" rx="1.5" fill="#F2E3C6" />
        <rect x="51" y="55" width="18" height="3" rx="1" fill="#B3261E" />
        <rect x="54" y="61" width="12" height="2" rx="1" fill="#B3261E" />
      </g>
      {variant === "dark" ? (
        <rect width="120" height="120" fill="#1F1A17" opacity="0.72" />
      ) : null}
    </svg>
  );
}

function Mark({ good }: { good: boolean }) {
  const Icon = good ? Check : X;
  return (
    <span
      aria-hidden
      className={cn(
        "absolute top-1.5 left-1.5 flex size-6 items-center justify-center rounded-full text-white",
        good ? "bg-teal-500" : "bg-crimson",
      )}
    >
      <Icon strokeWidth={ICON_STROKE_BOLD} className="size-3.5" />
    </span>
  );
}

function Tile({
  good,
  caption,
  children,
  className,
}: {
  good: boolean;
  caption: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <figure className="flex min-w-0 flex-col gap-1.5">
      <div
        className={cn(
          "relative aspect-square overflow-hidden rounded-md bg-neutral-bg3",
          className,
        )}
      >
        {children}
        <Mark good={good} />
      </div>
      <figcaption className="text-caption text-neutral-fg2">
        {caption}
      </figcaption>
    </figure>
  );
}

/**
 * "Photos that work" rail on the upload screen: three good examples (the
 * seller's own product photos when there are any) and two to avoid.
 */
export function PhotoExamples({ photos }: { photos: ExamplePhoto[] }) {
  const t = useTranslations("library.upload.examples");
  return (
    <section
      aria-labelledby="upload-examples"
      className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5"
    >
      <div className="flex flex-col gap-1">
        <h2 id="upload-examples" className="text-title3 text-neutral-fg1">
          {t("title")}
        </h2>
        <p className="text-body text-neutral-fg3">
          {photos.length > 0 ? t("bodyOwn") : t("body")}
        </p>
      </div>
      <div className="flex flex-col gap-2">
        <h3 className="text-subtitle text-neutral-fg1">{t("doTitle")}</h3>
        <div className="grid grid-cols-3 gap-3">
          {DO_CAPTIONS.map((key, index) => {
            const photo = photos[index];
            return (
              <Tile key={key} good caption={t(`do.${key}`)}>
                {photo ? (
                  /* Short-lived read links; next/image would cache them. */
                  <img
                    src={photo.src}
                    alt={photo.alt}
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                    className="size-full object-cover"
                  />
                ) : (
                  <JarDrawing variant="good" />
                )}
              </Tile>
            );
          })}
        </div>
      </div>
      <div className="flex flex-col gap-2">
        <h3 className="text-subtitle text-neutral-fg1">{t("dontTitle")}</h3>
        <div className="grid grid-cols-3 gap-3">
          <Tile good={false} caption={t("dont.blurry")}>
            <JarDrawing variant="blurry" />
          </Tile>
          <Tile good={false} caption={t("dont.dark")}>
            <JarDrawing variant="dark" />
          </Tile>
        </div>
      </div>
    </section>
  );
}
