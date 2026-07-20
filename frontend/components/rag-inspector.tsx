"use client";

import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  ShieldCheck,
  Target,
  FileText,
  MessageSquare,
  Sparkles,
  Zap,
  Filter,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ArrowLeft,
  ChevronRight,
} from "lucide-react";
import { SingleEvaluationResult } from "@/lib/api";

const GLASS_CARD =
  "bg-white/60 backdrop-blur-xl border border-black/5 shadow-[0_8px_32px_0_rgba(0,0,0,0.04)] rounded-3xl transition-all duration-300 hover:shadow-[0_12px_48px_0_rgba(0,0,0,0.08)] hover:bg-white/80";

interface RagInspectorProps {
  jobId: string;
  results: SingleEvaluationResult[];
  onBackToMonitor: () => void;
}

export const RagInspector: React.FC<RagInspectorProps> = ({
  jobId,
  results,
  onBackToMonitor,
}) => {
  const [maxFaithfulnessThreshold, setMaxFaithfulnessThreshold] = useState<number>(1.0);
  const [selectedIndex, setSelectedIndex] = useState<number>(0);

  const filteredResults = results.filter((item) => {
    const faithScore = item.metrics?.faithfulness?.score ?? 1.0;
    return faithScore <= maxFaithfulnessThreshold;
  });

  const selectedItem = filteredResults[selectedIndex] || filteredResults[0] || results[0];
  const faithfulnessMetric = selectedItem?.metrics?.faithfulness;
  const relevanceMetric = selectedItem?.metrics?.answer_relevance;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <button
            onClick={onBackToMonitor}
            className="p-2 rounded-full bg-white/60 backdrop-blur-md border border-black/5 text-neutral-700 hover:bg-white transition-all cursor-pointer shadow-sm"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <h2 className="text-xl font-medium tracking-tight text-neutral-900">
              RAG Inspector & Debugger
            </h2>
            <p className="text-xs text-neutral-400 font-medium mt-0.5">
              Job ID: <span className="font-mono text-black font-semibold">{jobId}</span> | {results.length} triplets évalués
            </p>
          </div>
        </div>

        {/* Faithfulness Filter Slider */}
        <div className="flex items-center gap-3 bg-white/70 backdrop-blur-md px-4 py-2 rounded-full border border-black/5 shadow-sm">
          <span className="text-xs text-neutral-500 font-medium">Filter by Faithfulness:</span>
          <input
            type="range"
            min="0.0"
            max="1.0"
            step="0.05"
            value={maxFaithfulnessThreshold}
            onChange={(e) => {
              setMaxFaithfulnessThreshold(parseFloat(e.target.value));
              setSelectedIndex(0);
            }}
            className="accent-black w-32 h-1 bg-neutral-200 rounded-lg appearance-none cursor-pointer"
          />
          <span className="text-xs font-mono font-bold text-black">
            ≤ {(maxFaithfulnessThreshold * 100).toFixed(0)}%
          </span>
        </div>
      </div>

      {/* Split-Screen Debugger View */}
      {filteredResults.length === 0 ? (
        <div className={`${GLASS_CARD} p-12 text-center text-neutral-400 font-medium`}>
          <AlertTriangle className="w-8 h-8 text-amber-500 mx-auto mb-2" />
          Aucun triplet ne correspond au filtre (Faithfulness ≤ {(maxFaithfulnessThreshold * 100).toFixed(0)}%).
        </div>
      ) : (
        <motion.div
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
          className={`${GLASS_CARD} p-0 overflow-hidden grid grid-cols-1 lg:grid-cols-12 min-h-[550px]`}
        >
          {/* Left Prompt List */}
          <div className="lg:col-span-5 border-r border-black/5 bg-white/40 p-4 space-y-3 overflow-y-auto max-h-[620px]">
            <span className="text-[10px] uppercase font-bold tracking-wider text-neutral-400 px-2 block">
              Prompts Évalués ({filteredResults.length})
            </span>

            {filteredResults.map((item, idx) => {
              const isSelected = selectedItem === item;
              const faith = item.metrics?.faithfulness?.score ?? 0;
              const isFailed = faith < 0.7;

              return (
                <div
                  key={idx}
                  onClick={() => setSelectedIndex(idx)}
                  className={`p-4 rounded-2xl border transition-all cursor-pointer ${
                    isSelected
                      ? "bg-white border-black/20 shadow-md shadow-black/5"
                      : isFailed
                      ? "bg-red-500/5 border-red-500/20 hover:bg-red-500/10"
                      : "bg-white/80 border-black/5 hover:border-black/20"
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-[10px] uppercase font-bold tracking-wider text-neutral-400">
                      Query #{idx + 1}
                    </span>
                    <span
                      className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                        isFailed
                          ? "bg-red-100 text-red-700"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      Score: {faith.toFixed(2)}
                    </span>
                  </div>
                  <p className="text-xs font-medium text-neutral-800 line-clamp-2">
                    {item.input.question}
                  </p>
                </div>
              );
            })}
          </div>

          {/* Right Detailed Inspector Panel */}
          {selectedItem && (
            <div className="lg:col-span-7 p-8 flex flex-col justify-between bg-white/60 space-y-6">
              <div className="space-y-6">
                {/* User Query */}
                <div>
                  <span className="text-[11px] font-semibold text-neutral-400 uppercase tracking-widest block mb-2">
                    User Query (Input)
                  </span>
                  <div className="p-4 rounded-2xl bg-neutral-100/80 text-xs font-medium text-neutral-900 border border-black/5">
                    "{selectedItem.input.question}"
                  </div>
                </div>

                {/* RAG Context Chunk */}
                <div>
                  <span className="text-[11px] font-semibold text-neutral-400 uppercase tracking-widest block mb-2">
                    Retrieved Context (Chunk)
                  </span>
                  <div className="p-4 rounded-2xl bg-neutral-100/50 text-xs text-neutral-600 font-mono leading-relaxed border border-black/5 max-h-36 overflow-y-auto">
                    {Array.isArray(selectedItem.input.context)
                      ? selectedItem.input.context.join("\n")
                      : selectedItem.input.context}
                  </div>
                </div>

                {/* LLM Output vs Verdict */}
                <div>
                  <span
                    className={`text-[11px] font-semibold uppercase tracking-widest mb-2 flex items-center gap-1 ${
                      (faithfulnessMetric?.score ?? 0) < 0.7
                        ? "text-red-500"
                        : "text-emerald-600"
                    }`}
                  >
                    {(faithfulnessMetric?.score ?? 0) < 0.7 ? (
                      <>
                        <AlertTriangle className="w-3.5 h-3.5" /> Hallucination Detected (Faithfulness{" "}
                        {((faithfulnessMetric?.score ?? 0) * 100).toFixed(0)}%)
                      </>
                    ) : (
                      <>
                        <CheckCircle2 className="w-3.5 h-3.5" /> Verdict Supported (Faithfulness{" "}
                        {((faithfulnessMetric?.score ?? 0) * 100).toFixed(0)}%)
                      </>
                    )}
                  </span>

                  <div
                    className={`p-4 rounded-2xl border text-xs leading-relaxed ${
                      (faithfulnessMetric?.score ?? 0) < 0.7
                        ? "bg-red-50/50 border-red-200 text-neutral-800"
                        : "bg-emerald-50/50 border-emerald-200 text-neutral-800"
                    }`}
                  >
                    <strong>Réponse Générée :</strong> "{selectedItem.input.answer}"
                    <br />
                    <br />
                    {faithfulnessMetric?.reasoning?.verdicts && (
                      <em className="text-[11px] text-neutral-600 font-sans block">
                        <strong>Verdict du Juge :</strong>{" "}
                        {faithfulnessMetric.reasoning.verdicts
                          .map((v: any) => v.reason)
                          .join(" ")}
                      </em>
                    )}
                  </div>
                </div>
              </div>

              {/* Action Buttons */}
              <div className="flex items-center justify-end gap-3 pt-4 border-t border-black/5">
                <button
                  onClick={onBackToMonitor}
                  className="px-4 py-2 text-xs font-medium text-neutral-600 hover:text-black transition cursor-pointer"
                >
                  Retour au Moniteur
                </button>
                <button className="px-5 py-2 text-xs font-medium bg-black text-white rounded-full hover:bg-neutral-800 transition cursor-pointer shadow-md">
                  Ré-évaluer le triplet
                </button>
              </div>
            </div>
          )}
        </motion.div>
      )}
    </div>
  );
};
