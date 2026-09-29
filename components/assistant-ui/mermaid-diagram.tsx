"use client";

import {
  type FC,
  memo,
  type MouseEvent as ReactMouseEvent,
  type PointerEvent as ReactPointerEvent,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
} from "react";

import { useAuiState } from "@assistant-ui/react";
import type { SyntaxHighlighterProps } from "@assistant-ui/react-markdown";
import {
  CodeIcon,
  DownloadIcon,
  EyeIcon,
  RotateCcwIcon,
  ZoomInIcon,
  ZoomOutIcon,
} from "lucide-react";
import mermaid from "mermaid";
import ShikiHighlighter from "react-shiki";

import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import { cn } from "@/lib/utils";

let mermaidTheme: "default" | "dark" | null = null;

function ensureMermaidInitialized(isDark: boolean) {
  const theme = isDark ? "dark" : "default";
  if (mermaidTheme === theme) {
    return;
  }

  mermaid.initialize({
    startOnLoad: false,
    securityLevel: "loose",
    theme,
    fontFamily:
      '"Segoe UI Variable", "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif',
  });

  mermaidTheme = theme;
}

function readIsDark() {
  return (
    typeof document !== "undefined" &&
    document.documentElement.classList.contains("dark")
  );
}

// Tracks the `.dark` class on <html> so diagrams re-render on theme switch.
function useIsDarkTheme() {
  const [isDark, setIsDark] = useState(false);

  useEffect(() => {
    setIsDark(readIsDark());
    const observer = new MutationObserver(() => setIsDark(readIsDark()));
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["class"],
    });
    return () => observer.disconnect();
  }, []);

  return isDark;
}

function isMermaidCodeComplete(input: string) {
  const normalized = input.trim();

  if (!normalized) {
    return false;
  }

  const lines = normalized
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);

  if (lines.length < 2) {
    return false;
  }

  const firstLine = lines[0]?.toLowerCase();

  if (
    !firstLine ||
    !/^(graph|flowchart|sequencediagram|classdiagram|statediagram-v2|statediagram|erdiagram|journey|gantt|pie|gitgraph|mindmap|timeline|quadrantchart|requirementdiagram|c4context|c4container|c4component|c4dynamic|c4deployment|xychart-beta|sankey-beta|block-beta)/.test(
      firstLine,
    )
  ) {
    return false;
  }

  const lastLine = lines[lines.length - 1] ?? "";

  return !/(?:-->|[-:,([{])$/.test(lastLine);
}

const ZOOM_MIN = 0.25;
const ZOOM_MAX = 4;
const ZOOM_STEP = 0.25;
const ZOOM_DEFAULT = 1;

type ActiveTab = "preview" | "code";

function exportSvgAsPng(
  svgMarkup: string,
  filename: string,
  background = "#ffffff",
) {
  const parser = new DOMParser();
  const doc = parser.parseFromString(svgMarkup, "image/svg+xml");
  const svgEl = doc.querySelector("svg");

  if (!svgEl) {
    return;
  }

  let width = svgEl.getAttribute("width");
  let height = svgEl.getAttribute("height");

  if (!width || !height) {
    const viewBox = svgEl.getAttribute("viewBox");
    if (viewBox) {
      const parts = viewBox.split(/[\s,]+/);
      width = parts[2] ?? "800";
      height = parts[3] ?? "600";
    } else {
      width = "800";
      height = "600";
    }
  }

  const numW = Number.parseFloat(width) || 800;
  const numH = Number.parseFloat(height) || 600;
  const scale = 2;

  svgEl.setAttribute("width", String(numW));
  svgEl.setAttribute("height", String(numH));

  const serializer = new XMLSerializer();
  const svgString = serializer.serializeToString(svgEl);
  const svgBlob = new Blob([svgString], {
    type: "image/svg+xml;charset=utf-8",
  });
  const url = URL.createObjectURL(svgBlob);

  const img = new Image();

  img.onload = () => {
    const canvas = document.createElement("canvas");
    canvas.width = numW * scale;
    canvas.height = numH * scale;

    const ctx = canvas.getContext("2d");

    if (!ctx) {
      URL.revokeObjectURL(url);
      return;
    }

    ctx.fillStyle = background;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

    URL.revokeObjectURL(url);

    canvas.toBlob((blob) => {
      if (!blob) {
        return;
      }

      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(a.href);
    }, "image/png");
  };

  img.onerror = () => {
    URL.revokeObjectURL(url);
  };

  img.src = url;
}

const TabSwitcher: FC<{
  activeTab: ActiveTab;
  onTabChange: (tab: ActiveTab) => void;
}> = ({ activeTab, onTabChange }) => {
  return (
    <div
      role="tablist"
      aria-label="Diagram view"
      className="flex items-center gap-0.5"
    >
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === "preview"}
        onClick={() => onTabChange("preview")}
        className={cn(
          "relative flex h-6 items-center gap-1 rounded-sm px-2 text-caption focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover",
          activeTab === "preview"
            ? "font-semibold text-foreground after:absolute after:inset-x-2 after:-bottom-1 after:h-0.5 after:rounded-full after:bg-primary"
            : "text-muted-foreground hover:text-foreground",
        )}
      >
        <EyeIcon className="size-3.5" strokeWidth={1.5} />
        Preview
      </button>
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === "code"}
        onClick={() => onTabChange("code")}
        className={cn(
          "relative flex h-6 items-center gap-1 rounded-sm px-2 text-caption focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover",
          activeTab === "code"
            ? "font-semibold text-foreground after:absolute after:inset-x-2 after:-bottom-1 after:h-0.5 after:rounded-full after:bg-primary"
            : "text-muted-foreground hover:text-foreground",
        )}
      >
        <CodeIcon className="size-3.5" strokeWidth={1.5} />
        Code
      </button>
    </div>
  );
};

const MermaidDiagramImpl: FC<SyntaxHighlighterProps> = ({ code }) => {
  const reactId = useId();

  const diagramId = useMemo(
    () => `mermaid-${reactId.replaceAll(":", "-")}`,
    [reactId],
  );

  const trimmedCode = useMemo(() => code.trim(), [code]);
  const isDark = useIsDarkTheme();

  const isMessageRunning = useAuiState(
    (s) => s.message.status?.type === "running",
  );

  const [svgMarkup, setSvgMarkup] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [activeTab, setActiveTab] = useState<ActiveTab>("preview");
  const [zoom, setZoom] = useState(ZOOM_DEFAULT);
  const [pan, setPan] = useState({ x: 0, y: 0 });

  const containerRef = useRef<HTMLDivElement>(null);
  const isDragging = useRef(false);
  const dragStart = useRef({ x: 0, y: 0 });
  const panStart = useRef({ x: 0, y: 0 });

  useEffect(() => {
    if (isMessageRunning && !isMermaidCodeComplete(trimmedCode)) {
      setSvgMarkup(null);
      setErrorMessage(null);
      return;
    }

    let isCancelled = false;

    const renderDiagram = async () => {
      try {
        ensureMermaidInitialized(isDark);
        const { svg } = await mermaid.render(diagramId, trimmedCode);

        if (!isCancelled) {
          setSvgMarkup(svg);
          setErrorMessage(null);
        }
      } catch (error) {
        if (!isCancelled) {
          setSvgMarkup(null);
          setErrorMessage(
            error instanceof Error
              ? error.message
              : "Failed to render Mermaid diagram.",
          );
          setActiveTab("code");
        }
      }
    };

    void renderDiagram();

    return () => {
      isCancelled = true;
    };
  }, [diagramId, trimmedCode, isMessageRunning, isDark]);

  const zoomIn = useCallback(() => {
    setZoom((prev) => Math.min(prev + ZOOM_STEP, ZOOM_MAX));
  }, []);

  const zoomOut = useCallback(() => {
    setZoom((prev) => Math.max(prev - ZOOM_STEP, ZOOM_MIN));
  }, []);

  const resetView = useCallback(() => {
    setZoom(ZOOM_DEFAULT);
    setPan({ x: 0, y: 0 });
  }, []);

  const handlePointerDown = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      if (event.button !== 0) {
        return;
      }

      isDragging.current = true;
      dragStart.current = { x: event.clientX, y: event.clientY };
      panStart.current = { ...pan };
      (event.currentTarget as HTMLDivElement).setPointerCapture(
        event.pointerId,
      );
      event.preventDefault();
    },
    [pan],
  );

  const handlePointerMove = useCallback(
    (event: ReactPointerEvent<HTMLDivElement>) => {
      if (!isDragging.current) {
        return;
      }

      const dx = event.clientX - dragStart.current.x;
      const dy = event.clientY - dragStart.current.y;

      setPan({
        x: panStart.current.x + dx,
        y: panStart.current.y + dy,
      });
    },
    [],
  );

  const handlePointerUp = useCallback(() => {
    isDragging.current = false;
  }, []);

  const handleDragStart = useCallback(
    (event: ReactMouseEvent<HTMLDivElement>) => {
      event.preventDefault();
    },
    [],
  );

  useEffect(() => {
    const el = containerRef.current;

    if (!el || activeTab !== "preview") {
      return;
    }

    const handleWheel = (event: WheelEvent) => {
      if (!event.ctrlKey && !event.metaKey) {
        return;
      }

      event.preventDefault();
      const delta = event.deltaY > 0 ? -ZOOM_STEP : ZOOM_STEP;

      setZoom((prev) => Math.min(Math.max(prev + delta, ZOOM_MIN), ZOOM_MAX));
    };

    el.addEventListener("wheel", handleWheel, { passive: false });

    return () => {
      el.removeEventListener("wheel", handleWheel);
    };
  }, [activeTab]);

  const handleDownload = useCallback(() => {
    if (!svgMarkup) {
      return;
    }

    exportSvgAsPng(
      svgMarkup,
      "mermaid-diagram.png",
      isDark ? "#292929" : "#ffffff",
    );
  }, [svgMarkup, isDark]);

  const isStreaming = isMessageRunning && !isMermaidCodeComplete(trimmedCode);
  const isLoading = !isStreaming && !svgMarkup && !errorMessage;
  const hasError = !!errorMessage;
  const hasPreview = !!svgMarkup && !hasError;

  const showZoomControls = activeTab === "preview" && hasPreview;
  const canDownload = hasPreview;

  const zoomPercent = `${Math.round(zoom * 100)}%`;

  return (
    <div className="mb-3 overflow-hidden rounded-b-lg border border-neutral-stroke1 bg-card">
      <div className="flex items-center justify-between gap-2 border-b border-neutral-stroke2 bg-neutral-bg2 px-2 py-1">
        <TabSwitcher activeTab={activeTab} onTabChange={setActiveTab} />

        <div className="flex items-center gap-0.5">
          {showZoomControls ? (
            <>
              <TooltipIconButton
                tooltip="Zoom out"
                onClick={zoomOut}
                disabled={zoom <= ZOOM_MIN}
              >
                <ZoomOutIcon />
              </TooltipIconButton>
              <span className="min-w-[4ch] text-center text-caption text-muted-foreground tabular-nums">
                {zoomPercent}
              </span>
              <TooltipIconButton
                tooltip="Zoom in"
                onClick={zoomIn}
                disabled={zoom >= ZOOM_MAX}
              >
                <ZoomInIcon />
              </TooltipIconButton>
              <TooltipIconButton tooltip="Reset view" onClick={resetView}>
                <RotateCcwIcon />
              </TooltipIconButton>
            </>
          ) : null}
          <TooltipIconButton
            tooltip="Download PNG"
            onClick={handleDownload}
            disabled={!canDownload}
          >
            <DownloadIcon />
          </TooltipIconButton>
        </div>
      </div>

      {activeTab === "preview" ? (
        isStreaming ? (
          <div className="bg-card px-4 py-3 text-body text-muted-foreground">
            Mermaid diagram is streaming...
          </div>
        ) : isLoading ? (
          <div className="bg-card px-4 py-3 text-body text-muted-foreground">
            Rendering Mermaid diagram...
          </div>
        ) : hasError ? (
          <div className="bg-status-danger-bg px-4 py-3 text-body text-status-danger-fg">
            {errorMessage}
          </div>
        ) : (
          <div
            ref={containerRef}
            onPointerDown={handlePointerDown}
            onPointerMove={handlePointerMove}
            onPointerUp={handlePointerUp}
            onPointerCancel={handlePointerUp}
            onDragStart={handleDragStart}
            className={cn(
              "relative overflow-hidden bg-card px-3 py-3",
              isDragging.current ? "cursor-grabbing" : "cursor-grab",
            )}
            style={{ touchAction: "none" }}
          >
            <div
              className={cn(
                "mermaid-diagram-wrapper origin-center transition-transform duration-75 [&_svg]:mx-auto [&_svg]:h-auto [&_svg]:max-w-full",
                "[&_.label]:text-body [&_.nodeLabel]:text-body [&_svg]:text-body",
              )}
              style={{
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              }}
              dangerouslySetInnerHTML={{ __html: svgMarkup! }}
            />
          </div>
        )
      ) : (
        <div className="[color-scheme:light] dark:[color-scheme:dark] [&_code]:font-mono [&_code]:text-[13px] [&_pre]:overflow-x-auto [&_pre]:rounded-none! [&_pre]:bg-neutral-bg3! [&_pre]:p-3 [&_pre]:font-mono [&_pre]:text-[13px] [&_pre]:leading-5">
          <ShikiHighlighter
            language="mermaid"
            theme={{
              dark: "github-dark",
              light: "github-light",
            }}
            addDefaultStyles={false}
            showLanguage={false}
            defaultColor="light-dark()"
          >
            {trimmedCode}
          </ShikiHighlighter>
        </div>
      )}
    </div>
  );
};

export const MermaidDiagram = memo(MermaidDiagramImpl);

MermaidDiagram.displayName = "MermaidDiagram";
