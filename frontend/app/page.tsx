"use client";

import React, { useState, useEffect } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  Play,
  Layers,
  Plus,
} from "lucide-react";
import { AnalyticsOverview } from "@/components/analytics-overview";
import { JobMonitor } from "@/components/job-monitor";
import { RagInspector } from "@/components/rag-inspector";
import { NewJobModal } from "@/components/new-job-modal";
import { fetchJobStatus, SingleEvaluationResult } from "@/lib/api";

const GLASS_PILL =
  "bg-white/40 backdrop-blur-md border border-black/5 rounded-full px-4 py-1.5 text-xs font-medium text-black/80";

export default function Home() {
  const [activeTab, setActiveTab] = useState<"overview" | "monitor" | "inspector">("overview");
  const [knownJobIds, setKnownJobIds] = useState<string[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [inspectionResults, setInspectionResults] = useState<SingleEvaluationResult[]>([]);
  const [isModalOpen, setIsModalOpen] = useState<boolean>(false);
  const [loadingInspection, setLoadingInspection] = useState<boolean>(false);

  const handleSelectJobForInspection = async (jobId: string) => {
    setSelectedJobId(jobId);
    setLoadingInspection(true);
    try {
      const statusData = await fetchJobStatus(jobId);
      if (statusData.result && Array.isArray(statusData.result)) {
        setInspectionResults(statusData.result);
      } else {
        setInspectionResults([]);
      }
      setActiveTab("inspector");
    } catch (err) {
      console.error("Failed to load inspection details:", err);
    } finally {
      setLoadingInspection(false);
    }
  };

  const handleJobLaunched = (newJobId: string) => {
    setKnownJobIds((prev) => [newJobId, ...prev]);
    setActiveTab("monitor");
  };

  return (
    <div className="min-h-screen bg-[#FAFAFA] text-black font-sans selection:bg-black selection:text-white relative overflow-hidden antialiased">
      {/* Dynamic Background Motion Spheres for Glass Effect */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden z-0">
        <motion.div
          animate={{
            x: [0, 40, 0],
            y: [0, -30, 0],
          }}
          transition={{ duration: 15, repeat: Infinity, ease: "easeInOut" }}
          className="absolute -top-40 -left-40 w-[600px] h-[600px] rounded-full bg-gradient-to-br from-neutral-200/50 to-stone-100/30 blur-[120px]"
        />
        <motion.div
          animate={{
            x: [0, -50, 0],
            y: [0, 50, 0],
          }}
          transition={{ duration: 18, repeat: Infinity, ease: "easeInOut" }}
          className="absolute top-1/2 -right-40 w-[500px] h-[500px] rounded-full bg-gradient-to-tr from-slate-200/40 to-gray-100/30 blur-[100px]"
        />
      </div>

      {/* FIXED GLASS NAVIGATION HEADER */}
      <header className="fixed top-6 inset-x-0 z-50 flex justify-center px-4 pointer-events-none">
        <div className="pointer-events-auto bg-white/70 backdrop-blur-2xl border border-black/5 shadow-2xl shadow-black/(0.03) rounded-full px-6 py-3 flex items-center gap-8 justify-between max-w-4xl w-full">
          {/* Logo Brand */}
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-full bg-black text-white flex items-center justify-center font-bold text-xs tracking-tighter shadow-md">
              LLM
            </div>
            <span className="font-semibold text-sm tracking-tight text-neutral-900">
              EVAL.STUDIO
            </span>
            <span className={GLASS_PILL}>v2.4 Production</span>
          </div>

          {/* Nav Items */}
          <nav className="flex items-center gap-1 bg-neutral-100/60 p-1 rounded-full border border-black/5">
            {[
              { id: "overview", label: "Overview" },
              { id: "monitor", label: "Job Monitor" },
              { id: "inspector", label: "RAG Debugger", disabled: !selectedJobId },
            ].map((tab) => (
              <button
                key={tab.id}
                disabled={tab.disabled}
                onClick={() => setActiveTab(tab.id as any)}
                className={`relative px-4 py-1.5 rounded-full text-xs font-medium transition-all duration-200 cursor-pointer ${
                  activeTab === tab.id
                    ? "text-black font-semibold"
                    : tab.disabled
                    ? "text-neutral-300 cursor-not-allowed"
                    : "text-neutral-500 hover:text-black"
                }`}
              >
                {activeTab === tab.id && (
                  <motion.div
                    layoutId="active-pill"
                    className="absolute inset-0 bg-white shadow-[0_2px_8px_rgba(0,0,0,0.08)] rounded-full z-0"
                    transition={{ type: "spring", stiffness: 500, damping: 35 }}
                  />
                )}
                <span className="relative z-10">{tab.label}</span>
              </button>
            ))}
          </nav>

          {/* Quick Action */}
          <button
            onClick={() => setIsModalOpen(true)}
            className="bg-black hover:bg-neutral-800 text-white rounded-full px-4 py-2 text-xs font-medium transition-all duration-200 flex items-center gap-2 shadow-lg shadow-black/10 cursor-pointer"
          >
            <Play className="w-3 h-3 fill-white" />
            <span>Run Test Suite</span>
          </button>
        </div>
      </header>

      {/* MAIN CONTENT AREA */}
      <main className="relative z-10 pt-32 pb-20 px-6 max-w-7xl mx-auto">
        {activeTab === "overview" && (
          <AnalyticsOverview onOpenNewJobModal={() => setIsModalOpen(true)} />
        )}

        {activeTab === "monitor" && (
          <JobMonitor
            knownJobIds={knownJobIds}
            onSelectJobForInspection={handleSelectJobForInspection}
          />
        )}

        {activeTab === "inspector" && selectedJobId && (
          loadingInspection ? (
            <div className="bg-white/60 backdrop-blur-xl border border-black/5 rounded-3xl p-12 text-center text-neutral-400 font-medium">
              <Activity className="w-6 h-6 animate-spin mx-auto mb-2 text-black" />
              Chargement des détails de l'évaluation...
            </div>
          ) : (
            <RagInspector
              jobId={selectedJobId}
              results={inspectionResults}
              onBackToMonitor={() => setActiveTab("monitor")}
            />
          )
        )}
      </main>

      {/* New Job Modal */}
      <NewJobModal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        onJobLaunched={handleJobLaunched}
      />
    </div>
  );
}
