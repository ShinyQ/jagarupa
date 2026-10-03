"use client";

import * as React from "react";

import { Upload } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa drop zone: white surface with a 16px radius and a dashed 1px input
  line; hover steps to the sand fill, drag-over turns the line clay over a
  clay tint. The default content is a sand icon tile plus two lines of copy.
*/
export type FileUploadProps = {
  accept?: string;
  multiple?: boolean;
  onChange?: (files: FileList | null) => void;
  disabled?: boolean;
  className?: string;
  children?: React.ReactNode;
};

export function FileUpload({
  accept,
  multiple,
  onChange,
  disabled,
  className,
  children,
}: FileUploadProps) {
  const inputRef = React.useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = React.useState(false);

  function handleDrop(e: React.DragEvent) {
    e.preventDefault();
    setDragOver(false);
    if (!disabled) onChange?.(e.dataTransfer.files);
  }

  return (
    <div
      onClick={() => !disabled && inputRef.current?.click()}
      onDragOver={(e) => {
        e.preventDefault();
        setDragOver(true);
      }}
      onDragLeave={() => setDragOver(false)}
      onDrop={handleDrop}
      className={cn(
        "group flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed border-input bg-card px-6 py-8 text-center focus-ring transition-colors duration-150 ease-jr hover:border-neutral-fg3 hover:bg-subtle-hover",
        dragOver && "border-primary bg-brand-subtle",
        disabled &&
          "cursor-not-allowed border-neutral-stroke2 bg-neutral-bg3 text-neutral-fg3",
        className,
      )}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        multiple={multiple}
        disabled={disabled}
        onChange={(e) => onChange?.(e.target.files)}
        className="sr-only"
      />
      {children ?? (
        <>
          <span className="mb-3 flex size-12 items-center justify-center rounded-md bg-neutral-bg3 text-neutral-fg1 group-hover:bg-neutral-bg4">
            <Upload className="size-5" strokeWidth={ICON_STROKE} />
          </span>
          <p className="text-body font-semibold text-neutral-fg1">
            Click or drag to upload
          </p>
          <p className="mt-1.5 text-caption text-neutral-fg3">
            {accept ? `Accepted: ${accept}` : "Any file type"}
          </p>
        </>
      )}
    </div>
  );
}
