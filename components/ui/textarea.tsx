import * as React from "react";

import {
  inputDisabledClassName,
  inputFocusClassName,
  inputSurfaceClassName,
} from "@/components/ui/input";
import { cn } from "@/lib/utils";

/*
  JagaRupa textarea: the shared input surface (12px radius, 1px input border,
  clay focus) at a comfortable multi-line height.
*/
export type TextAreaProps = React.TextareaHTMLAttributes<HTMLTextAreaElement>;

const TextArea = React.forwardRef<HTMLTextAreaElement, TextAreaProps>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        "flex min-h-24 w-full px-3 py-2.5",
        inputSurfaceClassName,
        inputFocusClassName,
        inputDisabledClassName,
        className,
      )}
      {...props}
    />
  ),
);
TextArea.displayName = "TextArea";

export { TextArea };

export { TextArea as Textarea };
