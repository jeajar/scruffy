import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors focus:outline-hidden focus:ring-2 focus:ring-ring focus:ring-offset-2",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-primary text-primary-foreground shadow-sm hover:bg-primary/80",
        secondary:
          "border-transparent bg-secondary text-secondary-foreground hover:bg-secondary/80",
        destructive:
          "border-transparent bg-destructive text-destructive-foreground shadow-sm hover:bg-destructive/80",
        movie:
          "border-blue-700/50 bg-blue-900/50 text-blue-300 ring-1 ring-inset ring-blue-700/50",
        tv: "border-purple-700/50 bg-purple-900/50 text-purple-300 ring-1 ring-inset ring-purple-700/50",
        processing:
          "border-indigo-700/50 bg-indigo-900/50 text-indigo-300 ring-1 ring-inset ring-indigo-700/50",
        safe: "border-green-700/50 bg-green-900/50 text-green-300 ring-1 ring-inset ring-green-700/50",
        warning:
          "border-yellow-700/50 bg-yellow-900/50 text-yellow-300 ring-1 ring-inset ring-yellow-700/50",
        danger:
          "border-red-700/50 bg-red-900/50 text-red-300 ring-1 ring-inset ring-red-700/50",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends
    React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

export { Badge };
