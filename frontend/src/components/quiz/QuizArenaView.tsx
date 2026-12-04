"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  HelpCircle,
  Info,
  Lightbulb,
  MessageSquareQuote,
  RefreshCw,
  Send,
  Sparkles,
  XCircle,
} from "lucide-react";
import { FeynmanInput } from "@/components/quiz/FeynmanInput";
import { ReasoningTracePanel } from "@/components/quiz/ReasoningTracePanel";
import { MathFormattedText } from "@/components/shared/MathFormattedText";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchNextQuizQuestion, submitQuizAnswer } from "@/lib/workspaceClient";
import { cn } from "@/lib/utils";
import type {
  AgentReasoningEvent,
  QuizDifficulty,
  QuizMode,
  QuizQuestion,
  QuizSubmissionResponse,
} from "@/types/vyom";

interface QuizArenaViewProps {
  workspaceId: string;
  initialConceptId?: string;
  initialTrace: AgentReasoningEvent[];
  onMockStatusChange: (isMock: boolean) => void;
  onAnswerSubmitted?: (isMock: boolean) => void;
}

const DIFFICULTY_BADGE: Record<
  QuizDifficulty,
  { variant: "verified" | "developing" | "contradiction"; label: string }
> = {
  Easy: { variant: "verified", label: "Difficulty: Easy" },
  Medium: { variant: "developing", label: "Difficulty: Medium" },
  Hard: { variant: "contradiction", label: "Difficulty: Hard" },
};

export function QuizArenaView({
  workspaceId,
  initialConceptId,
  initialTrace,
  onMockStatusChange,
  onAnswerSubmitted,
}: QuizArenaViewProps) {
  const [mode, setMode] = useState<QuizMode>("mcq");
  const [questionIndex, setQuestionIndex] = useState<number>(0);
  const [question, setQuestion] = useState<QuizQuestion | null>(null);
  const [loadingQuestion, setLoadingQuestion] = useState<boolean>(true);
  const [questionError, setQuestionError] = useState<string | null>(null);

  const [selectedOption, setSelectedOption] = useState<string>("");
  const [feynmanText, setFeynmanText] = useState<string>("");
  const [showHint, setShowHint] = useState<boolean>(false);

  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submission, setSubmission] = useState<QuizSubmissionResponse | null>(
    null
  );
  const [traceEvents, setTraceEvents] =
    useState<AgentReasoningEvent[]>(initialTrace);
  const [traceCollapsed, setTraceCollapsed] = useState<boolean>(false);
  const [isMockMode, setIsMockMode] = useState<boolean>(true);

  const loadQuestion = useCallback(
    async (targetMode: QuizMode, indexHint: number, conceptId?: string) => {
      setLoadingQuestion(true);
      setQuestionError(null);
      setSelectedOption("");
      setFeynmanText("");
      setSubmission(null);
      setShowHint(false);

      try {
        const res = await fetchNextQuizQuestion(
          workspaceId,
          targetMode,
          conceptId,
          indexHint
        );
        setQuestion(res.data);
        setIsMockMode(res.isMockFallback);
        onMockStatusChange(res.isMockFallback);
      } catch {
        setQuestionError("Failed to fetch next adaptive question.");
      } finally {
        setLoadingQuestion(false);
      }
    },
    [workspaceId, onMockStatusChange]
  );

  useEffect(() => {
    let active = true;
    fetchNextQuizQuestion(workspaceId, mode, initialConceptId, 0)
      .then((res) => {
        if (!active) return;
        setQuestion(res.data);
        setIsMockMode(res.isMockFallback);
        onMockStatusChange(res.isMockFallback);
      })
      .catch(() => {
        if (!active) return;
        setQuestionError("Failed to fetch next adaptive question.");
      })
      .finally(() => {
        if (active) setLoadingQuestion(false);
      });
    return () => {
      active = false;
    };
  }, [workspaceId, mode, initialConceptId, onMockStatusChange]);

  const handleModeSwitch = (nextMode: QuizMode) => {
    if (nextMode === mode) return;
    setLoadingQuestion(true);
    setQuestionError(null);
    setSelectedOption("");
    setFeynmanText("");
    setSubmission(null);
    setShowHint(false);
    setMode(nextMode);
    setQuestionIndex(0);
  };

  const handleSubmit = async () => {
    if (!question) return;
    const answer =
      mode === "mcq" ? selectedOption : feynmanText.trim();
    if (!answer) return;

    setSubmitting(true);
    try {
      const res = await submitQuizAnswer(workspaceId, question, answer);
      setSubmission(res.data);
      setIsMockMode(res.isMockFallback);
      onMockStatusChange(res.isMockFallback);
      onAnswerSubmitted?.(res.isMockFallback);

      if (res.data.reasoning_trace?.length) {
        setTraceEvents((prev) => [...res.data.reasoning_trace, ...prev].slice(0, 14));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleNextQuestion = () => {
    const nextIdx = questionIndex + 1;
    setQuestionIndex(nextIdx);
    loadQuestion(mode, nextIdx);
  };

  return (
    <div className="space-y-5">
      {/* Mode Bar */}
      <div className="flex flex-col gap-3 rounded-2xl border border-[#E7DCFF] bg-white p-3.5 sm:p-4 vyom-soft-shadow sm:flex-row sm:items-center sm:justify-between">
        <div className="inline-flex rounded-2xl border border-[#E7DCFF] bg-[#FFF9F3] p-1">
          <button
            type="button"
            onClick={() => handleModeSwitch("mcq")}
            className={cn(
              "inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold transition-all cursor-pointer",
              mode === "mcq"
                ? "vyom-cta-gradient text-white shadow-sm"
                : "text-[#10152F]/70 hover:text-[#5527C8]"
            )}
          >
            <HelpCircle className="h-4 w-4" />
            MCQ Mode
          </button>

          <button
            type="button"
            onClick={() => handleModeSwitch("feynman")}
            className={cn(
              "inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold transition-all cursor-pointer",
              mode === "feynman"
                ? "vyom-cta-gradient text-white shadow-sm"
                : "text-[#10152F]/70 hover:text-[#5527C8]"
            )}
          >
            <MessageSquareQuote className="h-4 w-4" />
            Feynman Mode (Voice &amp; Text)
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {isMockMode && (
            <Badge variant="orange">
              <Info className="h-3 w-3" />
              Mock Quiz &amp; Trace
            </Badge>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={handleNextQuestion}
            disabled={loadingQuestion}
          >
            <RefreshCw className="h-3.5 w-3.5" />
            New Prompt
          </Button>
        </div>
      </div>

      {/* Main Arena + Live Agent Trace Grid */}
      <div
        className={cn(
          "grid grid-cols-1 gap-5 items-start",
          traceCollapsed
            ? "xl:grid-cols-[minmax(0,1fr)_68px]"
            : "xl:grid-cols-[minmax(0,1.45fr)_minmax(340px,0.9fr)]"
        )}
      >
        {/* Left: Question / Feynman Card */}
        <div className="space-y-4">
          {/* Mobile/Tablet Collapsible Trace Trigger sits right above or below */}
          <div className="xl:hidden">
            <ReasoningTracePanel
              events={traceEvents}
              collapsed={traceCollapsed}
              onToggleCollapse={() => setTraceCollapsed((c) => !c)}
            />
          </div>

          {loadingQuestion ? (
            <Card className="flex h-80 flex-col items-center justify-center bg-white p-8">
              <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#E7DCFF] border-t-[#FF781F]" />
              <p className="mt-4 text-sm font-semibold text-[#10152F]">
                Preparing adaptive question...
              </p>
            </Card>
          ) : questionError || !question ? (
            <Card className="flex h-72 flex-col items-center justify-center bg-white p-8 text-center">
              <XCircle className="h-10 w-10 text-[#EF5350]" />
              <p className="mt-3 text-sm font-bold text-[#10152F]">
                {questionError ?? "No question available."}
              </p>
              <Button
                variant="vyom"
                className="mt-4"
                onClick={() => loadQuestion(mode, questionIndex)}
              >
                Retry
              </Button>
            </Card>
          ) : (
            <Card className="overflow-hidden bg-white">
              <CardHeader className="border-b border-[#F3EEFF] bg-gradient-to-r from-[#FFF3E8]/75 via-white to-[#F3EEFF]/80 p-5 sm:p-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="purple">
                      <Sparkles className="h-3 w-3" />
                      {question.concept_name}
                    </Badge>
                    <Badge variant={DIFFICULTY_BADGE[question.difficulty].variant}>
                      {DIFFICULTY_BADGE[question.difficulty].label}
                    </Badge>
                  </div>

                  {question.hint && (
                    <button
                      type="button"
                      onClick={() => setShowHint((h) => !h)}
                      className="inline-flex items-center gap-1 rounded-full border border-[#FFD5B5] bg-[#FFF3E8] px-3 py-1 text-xs font-semibold text-[#C8530A] hover:bg-[#FFE3CC] transition-colors cursor-pointer"
                    >
                      <Lightbulb className="h-3.5 w-3.5" />
                      {showHint ? "Hide Hint" : "Show Hint"}
                    </button>
                  )}
                </div>

                <CardTitle className="mt-3 text-base sm:text-lg font-extrabold leading-relaxed text-[#10152F]">
                  <MathFormattedText text={question.prompt} />
                </CardTitle>

                {showHint && question.hint && (
                  <div className="mt-3 rounded-xl border border-[#FFD5B5] bg-[#FFF3E8] px-3.5 py-2.5 text-xs text-[#9E4207]">
                    <span className="font-bold">Hint:</span> {question.hint}
                  </div>
                )}
              </CardHeader>

              <CardContent className="space-y-5 p-5 sm:p-6">
                {/* MCQ Mode Options */}
                {mode === "mcq" && question.options && (
                  <div className="space-y-3">
                    {question.options.map((opt) => {
                      const isSelected = selectedOption === opt.id;
                      const submitted = Boolean(submission);

                      return (
                        <button
                          key={opt.id}
                          type="button"
                          disabled={submitted || submitting}
                          onClick={() => setSelectedOption(opt.id)}
                          className={cn(
                            "flex w-full items-start gap-3.5 rounded-2xl border-2 p-4 text-left transition-all cursor-pointer disabled:cursor-default",
                            isSelected
                              ? "border-[#5527C8] bg-[#F3EEFF]/80 shadow-sm"
                              : "border-[#E7DCFF]/80 bg-[#FFF9F3]/60 hover:border-[#813DE0]/50 hover:bg-white"
                          )}
                        >
                          <span
                            className={cn(
                              "flex h-7 w-7 shrink-0 items-center justify-center rounded-xl text-xs font-extrabold transition-colors",
                              isSelected
                                ? "bg-gradient-to-br from-[#FF781F] to-[#5527C8] text-white"
                                : "bg-white text-[#5527C8] border border-[#E7DCFF]"
                            )}
                          >
                            {opt.label}
                          </span>
                          <span className="pt-0.5 text-sm font-medium text-[#10152F]">
                            {opt.text}
                          </span>
                        </button>
                      );
                    })}

                    {!submission && (
                      <div className="flex justify-end pt-2">
                        <Button
                          variant="vyom"
                          size="lg"
                          disabled={!selectedOption || submitting}
                          onClick={handleSubmit}
                        >
                          <Send className="h-4 w-4" />
                          {submitting ? "Checking Answer..." : "Submit Answer"}
                        </Button>
                      </div>
                    )}
                  </div>
                )}

                {/* Feynman Mode Voice + Text Input */}
                {mode === "feynman" && !submission && (
                  <FeynmanInput
                    value={feynmanText}
                    onChange={setFeynmanText}
                    onSubmit={handleSubmit}
                    submitting={submitting}
                  />
                )}

                {/* Post-Submission Feedback */}
                {submission && (
                  <div
                    className={cn(
                      "rounded-2xl border-2 p-5 space-y-4 transition-all",
                      submission.is_correct
                        ? "border-[#36B978]/45 bg-[#E7FAF1]/70"
                        : "border-[#FF781F]/45 bg-[#FFF3E8]/85"
                    )}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        {submission.is_correct ? (
                          <CheckCircle2 className="h-6 w-6 text-[#36B978]" />
                        ) : (
                          <AlertCircleIcon />
                        )}
                        <div>
                          <h4 className="text-sm font-extrabold text-[#10152F]">
                            {submission.feedback}
                          </h4>
                          <p className="text-xs text-[#10152F]/65">
                            Diagnostic Score: {submission.score}/100
                            {submission.next_difficulty
                              ? ` • Next Difficulty: ${submission.next_difficulty}`
                              : ""}
                          </p>
                        </div>
                      </div>

                      <Badge
                        variant={
                          submission.is_correct ? "verified" : "missing"
                        }
                      >
                        {submission.is_correct ? "Mastery Gain" : "Needs Review"}
                      </Badge>
                    </div>

                    <div className="rounded-xl border border-white/80 bg-white/90 p-4 text-sm leading-relaxed text-[#10152F]/85">
                      <p className="text-[11px] font-bold uppercase tracking-wider text-[#5527C8] mb-1">
                        Explanation
                      </p>
                      <MathFormattedText text={submission.explanation} />
                    </div>

                    {/* Feynman Rubric Breakdown if present */}
                    {(submission.feynman_strengths?.length ||
                      submission.feynman_gaps?.length) && (
                      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                        {submission.feynman_strengths &&
                          submission.feynman_strengths.length > 0 && (
                            <div className="rounded-xl border border-[#36B978]/35 bg-white/90 p-3.5">
                              <p className="text-xs font-bold text-[#1C7C4E]">
                                Strengths Captured
                              </p>
                              <ul className="mt-1.5 space-y-1 text-xs text-[#10152F]/80 list-disc pl-4">
                                {submission.feynman_strengths.map((s, i) => (
                                  <li key={i}>{s}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        {submission.feynman_gaps &&
                          submission.feynman_gaps.length > 0 && (
                            <div className="rounded-xl border border-[#FF781F]/35 bg-white/90 p-3.5">
                              <p className="text-xs font-bold text-[#C8530A]">
                                Points to Sharpen
                              </p>
                              <ul className="mt-1.5 space-y-1 text-xs text-[#10152F]/80 list-disc pl-4">
                                {submission.feynman_gaps.map((g, i) => (
                                  <li key={i}>{g}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                      </div>
                    )}

                    {/* Source Citation */}
                    {submission.citation && (
                      <div className="flex items-start gap-2 rounded-xl border border-[#E7DCFF] bg-white px-3.5 py-2.5 text-xs">
                        <BookOpen className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5527C8]" />
                        <div>
                          <span className="font-bold text-[#10152F]">
                            {submission.citation.filename} (Page{" "}
                            {submission.citation.page})
                          </span>
                          <p className="mt-0.5 text-[#10152F]/65">
                            &ldquo;{submission.citation.snippet}&rdquo;
                          </p>
                        </div>
                      </div>
                    )}

                    <div className="flex justify-end pt-1">
                      <Button variant="vyom" onClick={handleNextQuestion}>
                        Next Adaptive Question
                        <ArrowRight className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </div>

        {/* Desktop Collapsible Reasoning Trace Side Panel */}
        <div className="hidden xl:block">
          <ReasoningTracePanel
            events={traceEvents}
            collapsed={traceCollapsed}
            onToggleCollapse={() => setTraceCollapsed((c) => !c)}
          />
        </div>
      </div>
    </div>
  );
}

function AlertCircleIcon() {
  return <XCircle className="h-6 w-6 text-[#FF781F]" />;
}
