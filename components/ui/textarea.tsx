import * as React from "react";

import {
  inputDisabledClassName,
  inputFocusClassName,
  inputSurfaceClassName,
} from "@/components/ui/input";
import { cn } from "@/lib/utils";

export type TextAreaProps = React.TextareaHTMLAttributes<HTMLTextAreaElement>;

const TextArea = React.forwardRef<HTMLTextAreaElement, TextAreaProps>(
  ({ className, ...props }, ref) => (
    <textarea
      ref={ref}
      className={cn(
        "flex min-h-[80px] w-full px-2.5 py-1.5",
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
