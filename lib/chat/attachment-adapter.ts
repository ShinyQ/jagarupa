"use client";

import type {
  Attachment,
  AttachmentAdapter,
  CompleteAttachment,
  PendingAttachment,
  ThreadUserMessagePart,
} from "@assistant-ui/react";

import {
  beginThreadFileUpload,
  removeThreadFileAttachment,
  waitForThreadFileReady,
} from "@/lib/chat/thread-files";

type ChatAttachmentAdapterOptions = {
  allowedMimeTypes: readonly string[];
  maxSizeMb: number;
  threadId: string;
  fileSearchEnabled: boolean;
  fileSearchAllowedMimeTypes: readonly string[];
  maxThreadFiles: number;
  getCurrentThreadFileCount: () => number;
};

function readFileAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result as string);
    reader.onerror = () =>
      reject(reader.error ?? new Error("File read failed"));
    reader.readAsDataURL(file);
  });
}

function createAttachmentId(file: File): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${file.name}-${file.size}-${file.lastModified}`;
}

function formatSize(bytes: number): string {
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

function formatAllowedThreadFileTypes(): string {
  return "PDF, DOCX, PPT, TXT, or MD";
}

export class ChatAttachmentAdapter implements AttachmentAdapter {
  public readonly accept: string;

  private readonly allowedMimeTypes: readonly string[];
  private readonly maxSizeBytes: number;
  private readonly threadId: string;
  private readonly fileSearchEnabled: boolean;
  private readonly fileSearchAllowedMimeTypes: readonly string[];
  private readonly maxThreadFiles: number;
  private readonly getCurrentThreadFileCount: () => number;

  constructor({
    allowedMimeTypes,
    maxSizeMb,
    threadId,
    fileSearchEnabled,
    fileSearchAllowedMimeTypes,
    maxThreadFiles,
    getCurrentThreadFileCount,
  }: ChatAttachmentAdapterOptions) {
    this.allowedMimeTypes = allowedMimeTypes;
    this.maxSizeBytes = maxSizeMb * 1024 * 1024;
    this.threadId = threadId;
    this.fileSearchEnabled = fileSearchEnabled;
    this.fileSearchAllowedMimeTypes = fileSearchAllowedMimeTypes;
    this.maxThreadFiles = maxThreadFiles;
    this.getCurrentThreadFileCount = getCurrentThreadFileCount;
    this.accept =
      fileSearchEnabled && fileSearchAllowedMimeTypes.length > 0
        ? fileSearchAllowedMimeTypes.join(",")
        : allowedMimeTypes.length > 0
          ? allowedMimeTypes.join(",")
          : "*";
  }

  private shouldUseThreadFileSearch(contentType: string): boolean {
    return (
      this.fileSearchEnabled &&
      this.fileSearchAllowedMimeTypes.includes(contentType)
    );
  }

  async add({ file }: { file: File }): Promise<PendingAttachment> {
    if (this.maxSizeBytes > 0 && file.size > this.maxSizeBytes) {
      throw new Error(
        `This file is too large. Please upload a file up to ${formatSize(
          this.maxSizeBytes,
        )}.`,
      );
    }

    if (this.accept !== "*" && !this.accept.split(",").includes(file.type)) {
      throw new Error(
        `This file type is not supported. Please use ${formatAllowedThreadFileTypes()}.`,
      );
    }

    const pending: PendingAttachment = {
      id: createAttachmentId(file),
      type: file.type.startsWith("image/") ? "image" : "file",
      name: file.name,
      contentType: file.type,
      file,
      status: { type: "requires-action", reason: "composer-send" },
    };

    if (
      this.shouldUseThreadFileSearch(file.type || "application/octet-stream")
    ) {
      const currentCount = this.getCurrentThreadFileCount();
      if (this.maxThreadFiles > 0 && currentCount >= this.maxThreadFiles) {
        throw new Error(
          `You can attach up to ${this.maxThreadFiles} files in this chat. Remove one first to add another.`,
        );
      }
      void beginThreadFileUpload(this.threadId, pending.id, file);
      return {
        ...pending,
        status: { type: "running", reason: "uploading", progress: 10 },
      };
    }

    return pending;
  }

  async send(attachment: PendingAttachment): Promise<CompleteAttachment> {
    const contentType = attachment.contentType || "application/octet-stream";
    if (this.shouldUseThreadFileSearch(contentType)) {
      await waitForThreadFileReady(this.threadId, attachment.id);
      const content: ThreadUserMessagePart[] = [
        {
          type: "text",
          text: `Attached file: ${attachment.name}`,
        },
      ];

      return {
        ...attachment,
        content,
        status: { type: "complete" },
      };
    }

    const dataUrl = await readFileAsDataUrl(attachment.file);
    const content: ThreadUserMessagePart[] = contentType.startsWith("image/")
      ? [
          {
            type: "image",
            image: dataUrl,
            filename: attachment.name,
          },
        ]
      : [
          {
            type: "file",
            data: dataUrl,
            mimeType: contentType,
            filename: attachment.name,
          },
        ];

    return {
      ...attachment,
      content,
      status: { type: "complete" },
    };
  }

  async remove(attachment: Attachment): Promise<void> {
    const contentType = attachment.contentType || "application/octet-stream";
    if (!this.shouldUseThreadFileSearch(contentType)) {
      return;
    }

    await removeThreadFileAttachment(this.threadId, attachment.id);
  }
}
