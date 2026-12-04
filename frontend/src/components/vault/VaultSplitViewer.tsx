"use client";

import React, { useRef, useState } from "react";
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  FileImage,
  FileText,
  Info,
  RotateCcw,
  ScanText,
  Sparkles,
  Upload,
  XCircle,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { MathFormattedText } from "@/components/shared/MathFormattedText";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { uploadNoteToWorkspace } from "@/lib/workspaceClient";
import { cn } from "@/lib/utils";
import type { Citation, SourceType, VaultNoteDocument } from "@/types/vyom";

function inferUploadSourceType(filename: string): SourceType {
  const lower = filename.toLowerCase();
  if (lower.endsWith(".pdf")) return "textbook";
  if (lower.endsWith(".pptx")) return "slides";
  if (lower.endsWith(".txt") || lower.endsWith(".md")) return "typed_notes";
  return "handwritten_notes";
}

interface VaultSplitViewerProps {
  workspaceId: string;
  notes: VaultNoteDocument[];
  onNoteAdded: (note: VaultNoteDocument, isMockFallback: boolean) => void;
  isMockMode: boolean;
}

type AuditFilter = "all" | "missing" | "contradictions" | "verified";

function CitationPill({ citation }: { citation: Citation }) {
  return (
    <div className="mt-2.5 flex items-start gap-2 rounded-xl border border-[#E7DCFF] bg-white/85 px-3 py-2 text-xs text-[#10152F]/80">
      <BookOpen className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#5527C8]" />
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-1.5 font-semibold text-[#10152F]">
          <span className="truncate">{citation.filename}</span>
          <span className="rounded-md bg-[#F3EEFF] px-1.5 py-0.5 text-[10px] font-bold text-[#5527C8]">
            Page {citation.page}
          </span>
        </div>
        {citation.snippet && (
          <p className="mt-0.5 text-[11px] leading-relaxed text-[#10152F]/65">
            &ldquo;{citation.snippet}&rdquo;
          </p>
        )}
      </div>
    </div>
  );
}

export function VaultSplitViewer({
  workspaceId,
  notes,
  onNoteAdded,
  isMockMode,
}: VaultSplitViewerProps) {
  const [selectedId, setSelectedId] = useState<string>(notes[0]?.id ?? "");
  const [zoom, setZoom] = useState<number>(1);
  const [showRawOcr, setShowRawOcr] = useState<boolean>(false);
  const [auditFilter, setAuditFilter] = useState<AuditFilter>("all");
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadNotice, setUploadNotice] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);

  const activeNote =
    notes.find((n) => n.id === selectedId) ?? notes[0] ?? null;

  const handleZoomIn = () => setZoom((z) => Math.min(2.2, +(z + 0.2).toFixed(2)));
  const handleZoomOut = () =>
    setZoom((z) => Math.max(0.6, +(z - 0.2).toFixed(2)));
  const handleZoomReset = () => setZoom(1);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploadError(null);
    setUploadNotice(null);

    if (file.size > 25 * 1024 * 1024) {
      setUploadError("File exceeds the 25 MB upload limit.");
      e.target.value = "";
      return;
    }

    const isImage = file.type.startsWith("image/");
    const previewUrl = isImage
      ? URL.createObjectURL(file)
      : notes[0]?.image_url ?? "";

    setUploading(true);
    try {
      const detectedSourceType = inferUploadSourceType(file.name);
      const result = await uploadNoteToWorkspace(
        workspaceId,
        file,
        detectedSourceType,
        previewUrl
      );
      onNoteAdded(result.data, result.isMockFallback);
      setSelectedId(result.data.id);
      setZoom(1);
      if (result.notice) {
        setUploadNotice(result.notice);
      }
    } catch {
      setUploadError("Unable to process upload preview. Please try another image.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  if (!activeNote) {
    return (
      <Card className="border-dashed border-2 border-[#E7DCFF] bg-white/90 p-10 text-center">
        <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-[#F3EEFF] text-[#5527C8]">
          <FileImage className="h-7 w-7" />
        </div>
        <h2 className="mt-4 text-lg font-bold text-[#10152F]">
          No Handwritten Notes in Vault
        </h2>
        <p className="mx-auto mt-1 max-w-md text-sm text-[#10152F]/65">
          Upload a handwritten note image or PDF to view it side-by-side with
          extracted OCR text and Note Auditor findings.
        </p>
        <div className="mt-5">
          <Button
            variant="vyom"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
          >
            <Upload className="h-4 w-4" />
            Upload Note Image
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*,.pdf,.pptx,.txt,.md"
            className="hidden"
            onChange={handleFileChange}
          />
        </div>
      </Card>
    );
  }

  const missing = activeNote.audit_report.missing_concepts ?? [];
  const contradictions = activeNote.audit_report.contradictions ?? [];
  const partial = activeNote.audit_report.partially_covered_concepts ?? [];
  const verified = activeNote.audit_report.verified_concepts ?? [];

  const totalFindings =
    missing.length + contradictions.length + partial.length + verified.length;

  return (
    <div className="space-y-5">
      {/* Top Toolbar: Note Selector + Upload Action */}
      <div className="flex flex-col gap-3 rounded-2xl border border-[#E7DCFF] bg-white p-3.5 sm:p-4 vyom-soft-shadow lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-xs font-bold uppercase tracking-wider text-[#10152F]/50">
            Notes ({notes.length})
          </span>
          {notes.map((note) => {
            const active = note.id === activeNote.id;
            return (
              <button
                key={note.id}
                type="button"
                onClick={() => {
                  setSelectedId(note.id);
                  setZoom(1);
                }}
                className={cn(
                  "inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer",
                  active
                    ? "border-[#5527C8]/30 bg-gradient-to-r from-[#F3EEFF] to-[#FFF3E8] text-[#10152F] shadow-xs"
                    : "border-transparent bg-[#FFF9F3] text-[#10152F]/70 hover:border-[#E7DCFF] hover:bg-[#F3EEFF]/50"
                )}
              >
                <FileText
                  className={cn(
                    "h-3.5 w-3.5",
                    active ? "text-[#5527C8]" : "text-[#10152F]/45"
                  )}
                />
                <span className="max-w-[180px] truncate">{note.title}</span>
                <span className="rounded-md bg-white px-1.5 py-0.5 text-[10px] font-bold text-[#5527C8]">
                  p.{note.page}
                </span>
              </button>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {isMockMode && (
            <Badge variant="orange" className="py-1">
              <Info className="h-3 w-3" />
              Mock OCR &amp; Audit Data
            </Badge>
          )}
          <Button
            variant="vyom"
            size="sm"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
          >
            <Upload className="h-3.5 w-3.5" />
            {uploading ? "Uploading..." : "Upload Handwritten Note"}
          </Button>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*,.pdf,.pptx,.txt,.md"
            className="hidden"
            onChange={handleFileChange}
          />
        </div>
      </div>

      {/* Upload Feedback / Error Alerts */}
      {uploadError && (
        <div
          role="alert"
          className="flex items-center gap-2.5 rounded-2xl border border-[#EF5350]/40 bg-[#FEECEC] px-4 py-3 text-sm font-medium text-[#C62828]"
        >
          <XCircle className="h-4 w-4 shrink-0" />
          <span>{uploadError}</span>
        </div>
      )}

      {uploadNotice && (
        <div className="flex items-center gap-2.5 rounded-2xl border border-[#FFD5B5] bg-[#FFF3E8] px-4 py-2.5 text-xs font-medium text-[#A84307]">
          <Info className="h-4 w-4 shrink-0 text-[#FF781F]" />
          <span>{uploadNotice}</span>
        </div>
      )}

      {/* Split-Screen Panels */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* LEFT PANEL: ORIGINAL HANDWRITTEN NOTES */}
        <Card className="lg:col-span-6 flex flex-col overflow-hidden bg-white">
          <CardHeader className="border-b border-[#F3EEFF] bg-gradient-to-r from-[#FFF9F3] to-[#F3EEFF]/50 py-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#FFF3E8] text-[#FF781F]">
                    <FileImage className="h-4 w-4" />
                  </span>
                  <CardTitle className="truncate text-base">
                    Original Handwritten Note
                  </CardTitle>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-[#10152F]/65">
                  <span className="font-mono font-medium text-[#10152F]/80 truncate max-w-[230px]">
                    {activeNote.filename}
                  </span>
                  <span className="text-[#10152F]/30">•</span>
                  <Badge variant="purple" className="text-[11px]">
                    Page {activeNote.page} of {activeNote.total_pages}
                  </Badge>
                  <span className="text-[#10152F]/30">•</span>
                  <span>{activeNote.uploaded_at}</span>
                </div>
              </div>

              {/* Zoom Controls */}
              <div className="flex items-center gap-1 rounded-xl border border-[#E7DCFF] bg-white p-1">
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 rounded-lg"
                  onClick={handleZoomOut}
                  disabled={zoom <= 0.6}
                  aria-label="Zoom out note image"
                  title="Zoom out"
                >
                  <ZoomOut className="h-3.5 w-3.5" />
                </Button>
                <span className="min-w-[44px] text-center font-mono text-xs font-semibold text-[#10152F]">
                  {Math.round(zoom * 100)}%
                </span>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 rounded-lg"
                  onClick={handleZoomIn}
                  disabled={zoom >= 2.2}
                  aria-label="Zoom in note image"
                  title="Zoom in"
                >
                  <ZoomIn className="h-3.5 w-3.5" />
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-7 w-7 rounded-lg"
                  onClick={handleZoomReset}
                  disabled={zoom === 1}
                  aria-label="Reset image zoom"
                  title="Reset zoom"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                </Button>
              </div>
            </div>
          </CardHeader>

          <CardContent className="flex-1 p-4 sm:p-5">
            <div className="relative h-[430px] sm:h-[540px] w-full overflow-auto rounded-2xl border border-[#E7DCFF] bg-[#FFF9F3] p-4">
              <div className="flex min-h-full items-center justify-center">
                {activeNote.image_url ? (
                  /* eslint-disable-next-line @next/next/no-img-element */
                  <img
                    src={activeNote.image_url}
                    alt={`Original handwritten note: ${activeNote.filename}`}
                    style={{
                      transform: `scale(${zoom})`,
                      transformOrigin: "center top",
                    }}
                    className="max-w-full rounded-xl border border-[#E7DCFF]/80 bg-white shadow-md transition-transform duration-200"
                  />
                ) : (
                  <div className="flex flex-col items-center justify-center gap-2 p-8 text-center text-xs text-[#10152F]/60">
                    <FileText className="h-10 w-10 text-[#5527C8]/60" />
                    <span className="font-semibold text-[#10152F]">
                      {activeNote.filename}
                    </span>
                    <span>Document preview unavailable; extracted text shown on right.</span>
                  </div>
                )}
              </div>
            </div>
          </CardContent>
        </Card>

        {/* RIGHT PANEL: EXTRACTED TEXT & NOTE AUDITOR */}
        <div className="lg:col-span-6 flex flex-col gap-5">
          {/* Extracted OCR Text Card */}
          <Card className="bg-white overflow-hidden">
            <CardHeader className="border-b border-[#F3EEFF] bg-gradient-to-r from-[#F3EEFF]/70 to-[#FFFFFF] py-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-[#F3EEFF] text-[#5527C8]">
                    <ScanText className="h-4 w-4" />
                  </span>
                  <CardTitle className="text-base">
                    Extracted OCR &amp; Math Text
                  </CardTitle>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="blue">
                    Confidence: {activeNote.ocr_result.confidence_score.toFixed(1)}%
                  </Badge>
                  <button
                    type="button"
                    onClick={() => setShowRawOcr((prev) => !prev)}
                    className="rounded-lg border border-[#E7DCFF] bg-white px-2.5 py-1 text-[11px] font-semibold text-[#5527C8] hover:bg-[#F3EEFF] transition-colors cursor-pointer"
                  >
                    {showRawOcr ? "Show Formatted Math" : "View Raw OCR"}
                  </button>
                </div>
              </div>
            </CardHeader>

            <CardContent className="p-5">
              {activeNote.ocr_result.is_empty ? (
                <div className="rounded-xl border border-dashed border-[#FFD5B5] bg-[#FFF3E8] p-4 text-sm text-[#A84307]">
                  No readable text was extracted from this page.
                </div>
              ) : showRawOcr ? (
                <pre className="max-h-60 overflow-auto rounded-xl border border-[#E7DCFF] bg-[#FFF9F3] p-4 font-mono text-xs leading-relaxed text-[#10152F] whitespace-pre-wrap">
                  {activeNote.ocr_result.raw_text || activeNote.extracted_text}
                </pre>
              ) : (
                <div className="max-h-64 overflow-auto rounded-xl border border-[#E7DCFF]/70 bg-[#FFF9F3]/70 p-4 text-sm">
                  <MathFormattedText text={activeNote.extracted_text} />
                </div>
              )}

              {activeNote.source_references.length > 0 && (
                <div className="mt-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-[#10152F]/50">
                    Matched Reference Sources
                  </p>
                  <div className="mt-1.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {activeNote.source_references.map((ref, idx) => (
                      <div
                        key={`${ref.filename}-${idx}`}
                        className="flex items-center gap-2 rounded-xl border border-[#E7DCFF] bg-[#F3EEFF]/50 px-3 py-2 text-xs"
                      >
                        <BookOpen className="h-3.5 w-3.5 shrink-0 text-[#5527C8]" />
                        <span className="truncate font-semibold text-[#10152F]">
                          {ref.filename}
                        </span>
                        <span className="ml-auto shrink-0 rounded bg-white px-1.5 py-0.5 text-[10px] font-bold text-[#5527C8]">
                          p.{ref.page}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Note Auditor Badges & Findings Card */}
          <Card className="bg-white overflow-hidden">
            <CardHeader className="border-b border-[#F3EEFF] bg-gradient-to-r from-[#FFF3E8]/70 to-[#F3EEFF]/50 py-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-[#FF781F] to-[#813DE0] text-white">
                    <Sparkles className="h-4 w-4" />
                  </span>
                  <CardTitle className="text-base">
                    Note Auditor Insights
                  </CardTitle>
                </div>

                {/* Required Status Badges */}
                <div className="flex flex-wrap items-center gap-1.5">
                  <Badge variant="missing">
                    Missing: {missing.length}
                  </Badge>
                  <Badge variant="contradiction">
                    Contradictions: {contradictions.length}
                  </Badge>
                  <Badge variant="verified">
                    Verified: {verified.length}
                  </Badge>
                </div>
              </div>

              {activeNote.audit_report.summary && (
                <p className="mt-2 text-xs leading-relaxed text-[#10152F]/75">
                  {activeNote.audit_report.summary}
                </p>
              )}

              {/* Filter Chips */}
              <div className="mt-3 flex flex-wrap gap-1.5">
                {(
                  [
                    { id: "all", label: `All (${totalFindings})` },
                    { id: "contradictions", label: `Contradictions (${contradictions.length})` },
                    { id: "missing", label: `Missing (${missing.length})` },
                    { id: "verified", label: `Verified (${verified.length})` },
                  ] as const
                ).map((chip) => (
                  <button
                    key={chip.id}
                    type="button"
                    onClick={() => setAuditFilter(chip.id)}
                    className={cn(
                      "rounded-full px-3 py-1 text-xs font-semibold transition-all cursor-pointer",
                      auditFilter === chip.id
                        ? "bg-[#10152F] text-white shadow-xs"
                        : "bg-white text-[#10152F]/70 border border-[#E7DCFF] hover:bg-[#F3EEFF]"
                    )}
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </CardHeader>

            <CardContent className="max-h-[340px] space-y-3 overflow-auto p-5">
              {/* Contradictions & Errors */}
              {(auditFilter === "all" || auditFilter === "contradictions") &&
                contradictions.map((item, idx) => (
                  <div
                    key={`contra-${idx}`}
                    className="rounded-2xl border border-[#EF5350]/35 bg-[#FEECEC]/75 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <XCircle className="h-4 w-4 text-[#EF5350]" />
                        <h4 className="text-sm font-bold text-[#10152F]">
                          {item.concept}
                        </h4>
                      </div>
                      <Badge variant="contradiction">Contradiction</Badge>
                    </div>
                    <p className="mt-1.5 rounded-lg bg-white/80 px-2.5 py-1.5 font-mono text-xs text-[#C62828]">
                      In notes: &ldquo;{item.note_evidence}&rdquo;
                    </p>
                    <p className="mt-2 text-xs leading-relaxed text-[#10152F]/80">
                      {item.explanation}
                    </p>
                    {item.textbook_citation && (
                      <CitationPill citation={item.textbook_citation} />
                    )}
                  </div>
                ))}

              {/* Missing Concepts */}
              {(auditFilter === "all" || auditFilter === "missing") &&
                missing.map((item, idx) => (
                  <div
                    key={`miss-${idx}`}
                    className="rounded-2xl border border-[#FF781F]/35 bg-[#FFE3CC]/55 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <AlertTriangle className="h-4 w-4 text-[#FF781F]" />
                        <h4 className="text-sm font-bold text-[#10152F]">
                          {item.concept}
                        </h4>
                      </div>
                      <Badge variant="missing">Missing Concept</Badge>
                    </div>
                    <p className="mt-2 text-xs leading-relaxed text-[#10152F]/80">
                      {item.explanation}
                    </p>
                    {item.textbook_citation && (
                      <CitationPill citation={item.textbook_citation} />
                    )}
                  </div>
                ))}

              {/* Partially Covered Concepts */}
              {auditFilter === "all" &&
                partial.map((item, idx) => (
                  <div
                    key={`part-${idx}`}
                    className="rounded-2xl border border-[#FFB74D]/50 bg-[#FFF5E2]/80 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Info className="h-4 w-4 text-[#D97706]" />
                        <h4 className="text-sm font-bold text-[#10152F]">
                          {item.concept}
                        </h4>
                      </div>
                      <Badge variant="developing">Partial Coverage</Badge>
                    </div>
                    <p className="mt-1.5 text-xs text-[#10152F]/75">
                      <span className="font-semibold">Missing detail:</span>{" "}
                      {item.missing_details}
                    </p>
                    {item.textbook_citation && (
                      <CitationPill citation={item.textbook_citation} />
                    )}
                  </div>
                ))}

              {/* Verified Concepts */}
              {(auditFilter === "all" || auditFilter === "verified") &&
                verified.map((item, idx) => (
                  <div
                    key={`ver-${idx}`}
                    className="rounded-2xl border border-[#36B978]/35 bg-[#E7FAF1]/85 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <CheckCircle2 className="h-4 w-4 text-[#36B978]" />
                        <h4 className="text-sm font-bold text-[#10152F]">
                          {item.concept}
                        </h4>
                      </div>
                      <Badge variant="verified">Verified Content</Badge>
                    </div>
                    <p className="mt-1.5 rounded-lg bg-white/80 px-2.5 py-1.5 font-mono text-xs text-[#1C7C4E]">
                      {item.note_evidence}
                    </p>
                    <p className="mt-2 text-xs leading-relaxed text-[#10152F]/80">
                      {item.explanation}
                    </p>
                    {item.textbook_citation && (
                      <CitationPill citation={item.textbook_citation} />
                    )}
                  </div>
                ))}

              {totalFindings === 0 && (
                <div className="rounded-xl border border-dashed border-[#E7DCFF] bg-[#FFF9F3] p-6 text-center text-xs text-[#10152F]/65">
                  No audit findings recorded for this note yet.
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
