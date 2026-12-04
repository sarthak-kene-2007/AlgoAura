"use client";

import React, { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  AlertCircle,
  Mic,
  MicOff,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike extends Event {
  resultIndex: number;
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionErrorEventLike extends Event {
  error: string;
}

interface SpeechRecognitionInstanceLike extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  start: () => void;
  stop: () => void;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEventLike) => void) | null;
  onend: (() => void) | null;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionInstanceLike;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") return null;
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

interface FeynmanInputProps {
  value: string;
  onChange: (next: string) => void;
  onSubmit: () => void;
  submitting: boolean;
  disabled?: boolean;
}

const emptySubscribe = () => () => {};

export function FeynmanInput({
  value,
  onChange,
  onSubmit,
  submitting,
  disabled = false,
}: FeynmanInputProps) {
  const detectedSpeechSupport = useSyncExternalStore(
    emptySubscribe,
    () => Boolean(getSpeechRecognitionCtor()),
    () => true
  );
  const [speechBlockedAtRuntime, setSpeechBlockedAtRuntime] =
    useState<boolean>(false);
  const speechSupported = detectedSpeechSupport && !speechBlockedAtRuntime;
  const [isListening, setIsListening] = useState<boolean>(false);
  const [interimText, setInterimText] = useState<string>("");
  const [speechError, setSpeechError] = useState<string | null>(null);

  const recognitionRef = useRef<SpeechRecognitionInstanceLike | null>(null);
  const valueRef = useRef<string>(value);

  useEffect(() => {
    valueRef.current = value;
  }, [value]);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // Ignore teardown errors
        }
      }
    };
  }, []);

  const stopListening = () => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // Ignore stop errors
      }
    }
    setIsListening(false);
    setInterimText("");
  };

  const toggleMicrophone = () => {
    if (isListening) {
      stopListening();
      return;
    }

    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) {
      setSpeechBlockedAtRuntime(true);
      setSpeechError(
        "Voice recognition is not supported in this browser. Please type your explanation below."
      );
      return;
    }

    setSpeechError(null);

    try {
      const recognition = new Ctor();
      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.lang = "en-US";

      recognition.onresult = (event: SpeechRecognitionEventLike) => {
        let finalChunk = "";
        let interimChunk = "";

        for (let i = event.resultIndex; i < event.results.length; i++) {
          const res = event.results[i];
          const transcript = res[0]?.transcript ?? "";
          if (res.isFinal) {
            finalChunk += transcript;
          } else {
            interimChunk += transcript;
          }
        }

        if (finalChunk.trim()) {
          const current = valueRef.current.trim();
          const joined = current
            ? `${current} ${finalChunk.trim()}`
            : finalChunk.trim();
          onChange(joined);
        }
        setInterimText(interimChunk.trim());
      };

      recognition.onerror = (event: SpeechRecognitionErrorEventLike) => {
        if (
          event.error === "not-allowed" ||
          event.error === "service-not-allowed"
        ) {
          setSpeechError(
            "Microphone access was denied. Allow microphone permission in your browser settings or type your explanation."
          );
        } else if (event.error === "audio-capture") {
          setSpeechError(
            "No microphone device was detected. You can type your explanation directly."
          );
        } else if (event.error !== "aborted") {
          setSpeechError(
            `Speech recognition paused (${event.error}). You can edit your text or try again.`
          );
        }
        setIsListening(false);
        setInterimText("");
      };

      recognition.onend = () => {
        setIsListening(false);
        setInterimText("");
      };

      recognitionRef.current = recognition;
      recognition.start();
      setIsListening(true);
    } catch {
      setSpeechError(
        "Could not start voice recognition. Please type your explanation below."
      );
      setIsListening(false);
    }
  };

  const wordCount = value.trim() ? value.trim().split(/\s+/).length : 0;

  return (
    <div className="space-y-3">
      {/* Voice Controls Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-[#E7DCFF] bg-gradient-to-r from-[#F3EEFF]/70 via-[#FFF9F3] to-[#FFF3E8]/70 px-4 py-3">
        <div className="flex items-center gap-2.5">
          <Button
            type="button"
            variant={isListening ? "orange" : "purple" as never}
            size="sm"
            disabled={!speechSupported || disabled || submitting}
            onClick={toggleMicrophone}
            className={cn(
              isListening
                ? "bg-[#FF781F] text-white ring-4 ring-[#FF781F]/25 animate-pulse"
                : "bg-[#5527C8] text-white hover:bg-[#471FB0]"
            )}
          >
            {isListening ? (
              <>
                <MicOff className="h-4 w-4" />
                Stop Recording
              </>
            ) : (
              <>
                <Mic className="h-4 w-4" />
                Speak Explanation
              </>
            )}
          </Button>

          <span className="text-xs font-medium text-[#10152F]/70">
            {isListening
              ? "Listening... speak clearly, then edit if needed."
              : speechSupported
              ? "Use your voice or type directly below."
              : "Voice input unavailable in this browser — text mode active."}
          </span>
        </div>

        <div className="flex items-center gap-2">
          {isListening && (
            <Badge variant="orange">
              <span className="h-2 w-2 rounded-full bg-[#FF781F] animate-ping" />
              Live Mic
            </Badge>
          )}
          <span className="font-mono text-xs font-semibold text-[#10152F]/55">
            {wordCount} words
          </span>
        </div>
      </div>

      {/* Live Interim Speech Preview */}
      {interimText && (
        <div className="flex items-center gap-2 rounded-xl border border-[#FFD5B5] bg-[#FFF3E8] px-3.5 py-2 text-xs text-[#A84307]">
          <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#FF781F]" />
          <span className="italic">Recognizing: &ldquo;{interimText}&rdquo;</span>
        </div>
      )}

      {/* Graceful Permission / Browser Warning */}
      {speechError && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-[#FFB74D]/60 bg-[#FFF5E2] px-3.5 py-2.5 text-xs font-medium text-[#9A5800]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#D97706]" />
          <span>{speechError}</span>
        </div>
      )}

      {/* Editable Feynman Explanation Textarea */}
      <div className="relative">
        <label htmlFor="feynman-explanation-input" className="sr-only">
          Your Feynman Explanation
        </label>
        <textarea
          id="feynman-explanation-input"
          rows={6}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          disabled={disabled || submitting}
          placeholder="Explain the concept in plain, intuitive words as if teaching a classmate. You can speak with the microphone above and freely edit the transcribed text before submitting..."
          className="w-full resize-y rounded-2xl border border-[#E7DCFF] bg-white p-4 text-sm leading-relaxed text-[#10152F] placeholder:text-[#10152F]/40 focus:border-[#5527C8] focus:outline-none focus:ring-4 focus:ring-[#813DE0]/15 transition-all"
        />
      </div>

      {/* Footer Action Row */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={() => {
            stopListening();
            onChange("");
          }}
          disabled={!value || submitting}
        >
          <Trash2 className="h-3.5 w-3.5" />
          Clear Draft
        </Button>

        <Button
          type="button"
          variant="vyom"
          size="lg"
          disabled={!value.trim() || submitting || disabled}
          onClick={() => {
            stopListening();
            onSubmit();
          }}
        >
          <Send className="h-4 w-4" />
          {submitting ? "Evaluating Explanation..." : "Submit Explanation"}
        </Button>
      </div>
    </div>
  );
}
