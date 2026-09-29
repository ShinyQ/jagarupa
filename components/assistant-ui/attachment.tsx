"use client";

import { type FC, PropsWithChildren, useEffect, useState } from "react";

import {
  AttachmentPrimitive,
  ComposerPrimitive,
  MessagePrimitive,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import { FileText, PaperclipIcon, XIcon } from "lucide-react";
import { useShallow } from "zustand/shallow";

import { TooltipIconButton } from "@/components/assistant-ui/tooltip-icon-button";
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

const useFileSrc = (file: File | undefined) => {
  const [src, setSrc] = useState<string | undefined>(undefined);

  useEffect(() => {
    if (!file) {
      setSrc(undefined);
      return;
    }

    const objectUrl = URL.createObjectURL(file);
    setSrc(objectUrl);

    return () => {
      URL.revokeObjectURL(objectUrl);
    };
  }, [file]);

  return src;
};

const useAttachmentSrc = () => {
  const { file, src } = useAuiState(
    useShallow((s): { file?: File; src?: string } => {
      if (s.attachment.type !== "image") return {};
      if (s.attachment.file) return { file: s.attachment.file };
      const src = s.attachment.content?.filter((c) => c.type === "image")[0]
        ?.image;
      if (!src) return {};
      return { src };
    }),
  );

  return useFileSrc(file) ?? src;
};

type AttachmentPreviewProps = {
  src: string;
};

const AttachmentPreview: FC<AttachmentPreviewProps> = ({ src }) => {
  const [isLoaded, setIsLoaded] = useState(false);
  return (
    // Plain <img>: previews are blob:/data: URLs from local attachments, which
    // next/image cannot optimize.
    <img
      src={src}
      alt="Image Preview"
      className={cn(
        "block h-auto max-h-[80vh] w-auto max-w-full object-contain",
        isLoaded
          ? "aui-attachment-preview-image-loaded"
          : "aui-attachment-preview-image-loading invisible",
      )}
      onLoad={() => setIsLoaded(true)}
    />
  );
};

const AttachmentPreviewDialog: FC<PropsWithChildren> = ({ children }) => {
  const src = useAttachmentSrc();

  if (!src) return children;

  return (
    <Dialog>
      <DialogTrigger
        className="aui-attachment-preview-trigger cursor-pointer transition-colors duration-100 hover:bg-subtle-hover"
        asChild
      >
        {children}
      </DialogTrigger>
      <DialogContent className="aui-attachment-preview-dialog-content p-2 sm:max-w-3xl">
        <DialogTitle className="aui-sr-only sr-only">
          Image Attachment Preview
        </DialogTitle>
        <div className="aui-attachment-preview relative mx-auto flex max-h-[80dvh] w-full items-center justify-center overflow-hidden bg-background">
          <AttachmentPreview src={src} />
        </div>
      </DialogContent>
    </Dialog>
  );
};

const AttachmentThumb: FC<{ compact?: boolean }> = ({ compact = false }) => {
  const isImage = useAuiState((s) => s.attachment.type === "image");
  const src = useAttachmentSrc();

  return (
    <div className="aui-attachment-tile-avatar relative flex h-full w-full items-center justify-center overflow-hidden bg-muted">
      {isImage && src ? (
        // Plain <img>: see AttachmentPreview above.
        <img
          src={src}
          alt="Attachment preview"
          className="aui-attachment-tile-image h-full w-full object-cover"
        />
      ) : (
        <FileText
          className={cn(
            "aui-attachment-tile-fallback-icon text-muted-foreground",
            compact ? "size-4" : "size-7",
          )}
        />
      )}
    </div>
  );
};

const AttachmentUI: FC = () => {
  const aui = useAui();
  const isComposer = aui.attachment.source === "composer";

  const isImage = useAuiState((s) => s.attachment.type === "image");
  const typeLabel = useAuiState((s) => {
    const type = s.attachment.type;
    switch (type) {
      case "image":
        return "Image";
      case "document":
        return "Document";
      case "file":
        return "File";
      default:
        return type;
    }
  });

  if (isComposer) {
    return (
      <AttachmentPrimitive.Root className="aui-attachment-root aui-attachment-root-composer group/chip relative flex h-11 max-w-56 shrink-0 animate-fade-in items-center gap-2 rounded-md border border-neutral-stroke1 bg-neutral-bg2 py-1 pr-7 pl-1">
        <AttachmentPreviewDialog>
          <div
            className="aui-attachment-tile aui-attachment-tile-composer size-9 shrink-0 cursor-pointer overflow-hidden rounded-sm"
            role="button"
            id="attachment-tile"
            aria-label={`${typeLabel} attachment`}
          >
            <AttachmentThumb compact />
          </div>
        </AttachmentPreviewDialog>
        <div className="flex min-w-0 flex-col leading-tight">
          <span className="truncate text-caption font-semibold text-foreground">
            <AttachmentPrimitive.Name />
          </span>
          <span className="text-caption text-muted-foreground">
            {typeLabel}
          </span>
        </div>
        <AttachmentRemove />
      </AttachmentPrimitive.Root>
    );
  }

  return (
    <Tooltip>
      <AttachmentPrimitive.Root
        className={cn(
          "aui-attachment-root relative",
          isImage && "[&>#attachment-tile]:only:size-24",
        )}
      >
        <AttachmentPreviewDialog>
          <TooltipTrigger asChild>
            <div
              className="aui-attachment-tile size-14 cursor-pointer overflow-hidden rounded-lg border border-neutral-stroke1 bg-neutral-bg3 transition-opacity duration-100 hover:opacity-80"
              role="button"
              id="attachment-tile"
              aria-label={`${typeLabel} attachment`}
            >
              <AttachmentThumb />
            </div>
          </TooltipTrigger>
        </AttachmentPreviewDialog>
      </AttachmentPrimitive.Root>
      <TooltipContent side="top">
        <AttachmentPrimitive.Name />
      </TooltipContent>
    </Tooltip>
  );
};

const AttachmentRemove: FC = () => {
  return (
    <AttachmentPrimitive.Remove asChild>
      <TooltipIconButton
        tooltip="Remove file"
        className="aui-attachment-tile-remove absolute top-1/2 right-1 size-5 -translate-y-1/2 rounded-sm p-0.5 text-muted-foreground hover:bg-subtle-hover hover:text-status-danger-fg"
        side="top"
      >
        <XIcon
          className="aui-attachment-remove-icon size-3.5"
          strokeWidth={1.5}
        />
      </TooltipIconButton>
    </AttachmentPrimitive.Remove>
  );
};

export const UserMessageAttachments: FC = () => {
  return (
    <div className="aui-user-message-attachments-end col-span-full col-start-1 row-start-1 flex w-full flex-row justify-end gap-2">
      <MessagePrimitive.Attachments components={{ Attachment: AttachmentUI }} />
    </div>
  );
};

export const ComposerAttachments: FC = () => {
  return (
    <div className="aui-composer-attachments flex w-full scrollbar-thin flex-row items-center gap-2 overflow-x-auto px-1 pt-1 pb-1.5 empty:hidden">
      <ComposerPrimitive.Attachments
        components={{ Attachment: AttachmentUI }}
      />
    </div>
  );
};

export const ComposerAddAttachment: FC = () => {
  return (
    <ComposerPrimitive.AddAttachment asChild>
      <TooltipIconButton
        tooltip="Add Attachment"
        side="top"
        variant="ghost"
        size="icon"
        className="aui-composer-add-attachment size-8 rounded-md p-1 text-muted-foreground hover:bg-subtle-hover hover:text-foreground"
        aria-label="Add Attachment"
      >
        <PaperclipIcon
          className="aui-attachment-add-icon size-4"
          strokeWidth={1.5}
        />
      </TooltipIconButton>
    </ComposerPrimitive.AddAttachment>
  );
};
