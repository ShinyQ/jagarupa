import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// Teach tailwind-merge the custom Fluent type ramp so `text-body` is treated as a
// font size (not a color) and does not get dropped next to `text-foreground`.
const twMerge = extendTailwindMerge({
  extend: {
    theme: {
      text: [
        "2xs",
        "xs-sm",
        "caption",
        "body",
        "dense",
        "subtitle",
        "title3",
        "title2",
        "title1",
        "large-title",
        "display",
        "title",
        "heading",
      ],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
