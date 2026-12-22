"use client";

import type { HTMLMotionProps, Variants } from "motion/react";
import { motion } from "motion/react";
import * as React from "react";

import { cn } from "@/lib/utils";

export type ShimmeringTextProps = Omit<HTMLMotionProps<"span">, "children"> & {
  text: string;
  duration?: number;
  isStopped?: boolean;
};

/**
 * Pieces that animate one after another. Latin text shimmers per character; Indic scripts
 * (Devanagari etc.) shimmer per word, because wrapping each code unit in its own inline-block
 * breaks shaping — vowel signs and conjuncts detach from their consonants ("गुणवत्ता" -> "ग ु ण…").
 */
function splitPieces(text: string): string[] {
  if (/[\u0900-\u0DFF]/.test(text)) return text.split(/(\s+)/).filter(Boolean);
  return text.split("");
}

export function ShimmeringText({
  text,
  duration = 1,
  isStopped = false,
  className,
  ...props
}: ShimmeringTextProps) {
  const pieces = React.useMemo(() => splitPieces(text ?? ""), [text]);
  const count = Math.max(pieces.length, 1);
  const createCharVariants = React.useCallback(
    (charIndex: number): Variants => ({
      running: {
        color: ["var(--color)", "var(--shimmering-color)", "var(--color)"],
        transition: {
          duration,
          repeat: Infinity,
          repeatType: "loop" as const,
          repeatDelay: count * 0.05,
          delay: (charIndex * duration) / count,
          ease: "easeInOut",
        },
      },
      stopped: {
        color: "var(--color)",
        transition: {
          duration: duration * 0.5,
          ease: "easeOut",
        },
      },
    }),
    [duration, count]
  );

  return (
    <motion.span
      className={cn(
        "inline-block select-none",
        "[--color:var(--color-zinc-400)] [--shimmering-color:var(--color-zinc-950)]",
        "dark:[--color:var(--color-zinc-600)] dark:[--shimmering-color:var(--color-zinc-50)]",
        className
      )}
      {...props}
    >
      {pieces.map((char, i) => (
        <motion.span
          key={i}
          className="inline-block whitespace-pre"
          initial="stopped"
          animate={isStopped ? "stopped" : "running"}
          variants={createCharVariants(i)}
        >
          {char}
        </motion.span>
      ))}
    </motion.span>
  );
}
