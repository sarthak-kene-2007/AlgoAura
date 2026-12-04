"use client";

import React, { useMemo } from "react";
import katex from "katex";
import { cn } from "@/lib/utils";

interface MathFormattedTextProps {
  text: string;
  className?: string;
}

interface TextSegment {
  type: "text" | "inline-math" | "block-math";
  content: string;
}

function parseMathSegments(input: string): TextSegment[] {
  const segments: TextSegment[] = [];
  const pattern = /(\$\$[\s\S]+?\$\$|\$[^$\n]+?\$)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(input)) !== null) {
    if (match.index > lastIndex) {
      segments.push({
        type: "text",
        content: input.slice(lastIndex, match.index),
      });
    }
    const token = match[0];
    if (token.startsWith("$$") && token.endsWith("$$")) {
      segments.push({
        type: "block-math",
        content: token.slice(2, -2).trim(),
      });
    } else {
      segments.push({
        type: "inline-math",
        content: token.slice(1, -1).trim(),
      });
    }
    lastIndex = pattern.lastIndex;
  }

  if (lastIndex < input.length) {
    segments.push({
      type: "text",
      content: input.slice(lastIndex),
    });
  }

  return segments;
}

function renderLatexHtml(expr: string, displayMode: boolean): string | null {
  try {
    return katex.renderToString(expr, {
      displayMode,
      throwOnError: false,
      strict: false,
    });
  } catch {
    return null;
  }
}

/**
 * Renders extracted OCR text or math-rich explanations, formatting inline ($...$)
 * and block ($$...$$) LaTeX expressions safely via KaTeX.
 */
export function MathFormattedText({ text, className }: MathFormattedTextProps) {
  const segments = useMemo(() => parseMathSegments(text), [text]);

  return (
    <div className={cn("space-y-2 leading-relaxed text-[#10152F]/90", className)}>
      {segments.map((seg, idx) => {
        if (seg.type === "text") {
          return (
            <span key={idx} className="whitespace-pre-wrap">
              {seg.content}
            </span>
          );
        }

        const displayMode = seg.type === "block-math";
        const html = renderLatexHtml(seg.content, displayMode);

        if (!html) {
          return (
            <code
              key={idx}
              className="rounded bg-[#F3EEFF] px-1.5 py-0.5 font-mono text-xs text-[#5527C8]"
            >
              {seg.content}
            </code>
          );
        }

        if (displayMode) {
          return (
            <div
              key={idx}
              className="my-2 overflow-x-auto rounded-xl border border-[#E7DCFF] bg-[#F3EEFF]/65 px-4 py-3 text-center"
              dangerouslySetInnerHTML={{ __html: html }}
            />
          );
        }

        return (
          <span
            key={idx}
            className="mx-0.5 inline-block rounded-md bg-[#F3EEFF]/70 px-1.5 py-0.5 align-middle text-[#10152F]"
            dangerouslySetInnerHTML={{ __html: html }}
          />
        );
      })}
    </div>
  );
}
