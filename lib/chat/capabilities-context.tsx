"use client";

import {
  createContext,
  type ReactNode,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

export type MultimodalCapabilities = {
  enabled: boolean;
  maxSizeMb: number;
  allowedMimeTypes: string[];
};

export type FileSearchCapabilities = {
  enabled: boolean;
  maxSizeMb: number;
  allowedMimeTypes: string[];
  maxFilesPerThread: number;
};

export type Capabilities = {
  multimodal: MultimodalCapabilities;
  fileSearch: FileSearchCapabilities;
};

const DISABLED: Capabilities = {
  multimodal: { enabled: false, maxSizeMb: 0, allowedMimeTypes: [] },
  fileSearch: {
    enabled: false,
    maxSizeMb: 0,
    allowedMimeTypes: [],
    maxFilesPerThread: 0,
  },
};

type CapabilitiesContextValue = {
  capabilities: Capabilities;
  isLoading: boolean;
  error: string | null;
};

const CapabilitiesContext = createContext<CapabilitiesContextValue | null>(
  null,
);

export function CapabilitiesProvider({ children }: { children: ReactNode }) {
  const [capabilities, setCapabilities] = useState<Capabilities>(DISABLED);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await fetch("/api/v1/capabilities", { cache: "no-store" });
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = (await res.json()) as Capabilities;
        if (!cancelled) setCapabilities(data);
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error ? err.message : "Failed to load capabilities",
          );
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const value = useMemo<CapabilitiesContextValue>(
    () => ({ capabilities, isLoading, error }),
    [capabilities, isLoading, error],
  );

  return (
    <CapabilitiesContext.Provider value={value}>
      {children}
    </CapabilitiesContext.Provider>
  );
}

export function useCapabilities(): CapabilitiesContextValue {
  const ctx = useContext(CapabilitiesContext);
  if (!ctx) {
    throw new Error(
      "useCapabilities must be used inside <CapabilitiesProvider>",
    );
  }
  return ctx;
}

export function useMultimodal(): MultimodalCapabilities {
  return useCapabilities().capabilities.multimodal;
}

export function useFileSearchCapabilities(): FileSearchCapabilities {
  return useCapabilities().capabilities.fileSearch;
}
