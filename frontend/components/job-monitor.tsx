"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  CheckCircle2,
  Clock,
  ExternalLink,
  AlertTriangle,
  RefreshCw,
  Search,
} from "lucide-react";
import { fetchJobStatus, JobStatusResponse } from "@/lib/api";

const GLASS_CARD =
  "bg-white/60 backdrop-blur-xl border border-black/5 shadow-[0_8px_32px_0_rgba(0,0,0,0.04)] rounded-3xl transition-all duration-300 hover:shadow-[0_12px_48px_0_rgba(0,0,0,0.08)] hover:bg-white/80";

interface JobMonitorProps {
  onSelectJobForInspection: (jobId: string) => void;
  knownJobIds: string[];
}

export const JobMonitor: React.FC<JobMonitorProps> = ({
  onSelectJobForInspection,
  knownJobIds,
}) => {
  const [jobs, setJobs] = useState<JobStatusResponse[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchQuery, setSearchQuery] = useState<string>("");

  const refreshAllJobs = async () => {
    setLoading(true);
    try {
      const fetched: JobStatusResponse[] = [];
      for (const id of knownJobIds) {
        try {
          const res = await fetchJobStatus(id);
          fetched.push(res);
        } catch (err) {
          console.warn(`Could not fetch job ${id}`, err);
        }
      }
      setJobs(fetched);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshAllJobs();
    const interval = setInterval(() => {
      refreshAllJobs();
    }, 2500);
    return () => clearInterval(interval);
  }, [knownJobIds]);

  const filteredJobs = jobs.filter(
    (j) =>
      j.job_id.toLowerCase().includes(searchQuery.toLowerCase()) ||
      j.status.toLowerCase().includes(searchQuery.toLowerCase()) ||
      j.job_type.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-medium tracking-tight text-neutral-900">
            Moniteur de Tâches en Temps Réel
          </h2>
          <p className="text-xs text-neutral-400 font-medium mt-0.5">
            Suivi temps réel des workers d'arrière-plan et progression live.
          </p>
        </div>

        <button
          onClick={refreshAllJobs}
          className="bg-white/80 backdrop-blur-md border border-black/5 hover:bg-white text-neutral-800 rounded-full px-4 py-1.5 text-xs font-medium transition-all shadow-sm flex items-center gap-2 cursor-pointer"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin text-black" : ""}`} />
          Actualiser
        </button>
      </div>

      {/* Search Input */}
      <div className="flex items-center gap-3 bg-white/70 backdrop-blur-md px-4 py-2.5 rounded-full border border-black/5 shadow-sm">
        <Search className="w-4 h-4 text-neutral-400" />
        <input
          type="text"
          placeholder="Rechercher par Job ID, Statut ou Type..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="bg-transparent text-xs text-black focus:outline-none w-full placeholder:text-neutral-400 font-medium"
        />
      </div>

      {/* Jobs Table Panel */}
      <motion.div
        initial={{ opacity: 0, y: 15 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        className={`${GLASS_CARD} p-0 overflow-hidden`}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-neutral-700">
            <thead className="bg-neutral-100/50 text-[10px] uppercase tracking-wider text-neutral-400 font-semibold border-b border-black/5">
              <tr>
                <th className="px-6 py-4">Job ID</th>
                <th className="px-6 py-4">Type</th>
                <th className="px-6 py-4">Statut</th>
                <th className="px-6 py-4">Progression Live</th>
                <th className="px-6 py-4">Items</th>
                <th className="px-6 py-4">Coût ($ USD)</th>
                <th className="px-6 py-4 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-black/5">
              {filteredJobs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-6 py-12 text-center text-neutral-400 font-medium">
                    {loading
                      ? "Chargement des tâches..."
                      : "Aucun job d'évaluation trouvé. Lancez une nouvelle tâche !"}
                  </td>
                </tr>
              ) : (
                filteredJobs.map((job) => {
                  const isRunning = job.status === "RUNNING";
                  const isCompleted = job.status === "COMPLETED";
                  const isFailed = job.status === "FAILED";

                  return (
                    <tr key={job.job_id} className="hover:bg-white/90 transition-colors">
                      <td className="px-6 py-4 font-mono font-semibold text-neutral-900">
                        {job.job_id.slice(0, 16)}...
                      </td>

                      <td className="px-6 py-4 font-medium">
                        <span className="px-2.5 py-1 rounded-full bg-black/5 text-[11px] font-semibold text-black">
                          {job.job_type === "EVALUATION" ? "LLM Eval" : "Synth Gen"}
                        </span>
                      </td>

                      <td className="px-6 py-4">
                        {job.status === "PENDING" && (
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-neutral-200/60 text-neutral-600 text-[11px] font-semibold">
                            <Clock className="w-3 h-3" /> PENDING
                          </span>
                        )}
                        {isRunning && (
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-blue-100 text-blue-800 text-[11px] font-semibold animate-pulse">
                            <Activity className="w-3 h-3 animate-spin" /> RUNNING
                          </span>
                        )}
                        {isCompleted && (
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-100 text-emerald-800 text-[11px] font-semibold">
                            <CheckCircle2 className="w-3 h-3" /> COMPLETED
                          </span>
                        )}
                        {isFailed && (
                          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-red-100 text-red-700 text-[11px] font-semibold">
                            <AlertTriangle className="w-3 h-3" /> FAILED
                          </span>
                        )}
                      </td>

                      <td className="px-6 py-4 w-48">
                        <div className="space-y-1">
                          <div className="flex justify-between text-[11px] font-medium text-neutral-500">
                            <span>{job.progress}%</span>
                          </div>
                          <div className="h-1.5 w-full bg-neutral-200/60 rounded-full overflow-hidden">
                            <div
                              className={`h-full transition-all duration-500 rounded-full ${
                                isCompleted
                                  ? "bg-emerald-500"
                                  : isFailed
                                  ? "bg-red-500"
                                  : "bg-black"
                              }`}
                              style={{ width: `${job.progress}%` }}
                            />
                          </div>
                        </div>
                      </td>

                      <td className="px-6 py-4 font-mono font-medium text-neutral-800">
                        {job.processed_items} / {job.total_items}
                      </td>

                      <td className="px-6 py-4 font-mono font-semibold text-neutral-900">
                        ${job.cost_usd.toFixed(6)}
                      </td>

                      <td className="px-6 py-4 text-right">
                        {isCompleted && (
                          <button
                            onClick={() => onSelectJobForInspection(job.job_id)}
                            className="bg-black hover:bg-neutral-800 text-white rounded-full px-3.5 py-1 text-[11px] font-medium transition-all shadow-sm inline-flex items-center gap-1 cursor-pointer"
                          >
                            <span>Inspecter</span>
                            <ExternalLink className="w-3 h-3" />
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </motion.div>
    </div>
  );
};
