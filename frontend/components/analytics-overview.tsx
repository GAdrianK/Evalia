"use client";

import React from "react";
import { motion } from "framer-motion";
import {
  ShieldCheck,
  Target,
  Zap,
  DollarSign,
  Activity,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  BarChart,
  Bar,
} from "recharts";

const GLASS_CARD =
  "bg-white/60 backdrop-blur-xl border border-black/5 shadow-[0_8px_32px_0_rgba(0,0,0,0.04)] rounded-3xl transition-all duration-300 hover:shadow-[0_12px_48px_0_rgba(0,0,0,0.08)] hover:bg-white/80";

const TREND_DATA = [
  { epoch: "v1.0 Base", faithfulness: 0.62, relevance: 0.70, cost: 0.0012 },
  { epoch: "v1.1 Chunking", faithfulness: 0.75, relevance: 0.78, cost: 0.0018 },
  { epoch: "v1.2 Hybrid", faithfulness: 0.84, relevance: 0.81, cost: 0.0024 },
  { epoch: "v1.3 Reranker", faithfulness: 0.91, relevance: 0.89, cost: 0.0031 },
  { epoch: "v2.4 Prod", faithfulness: 0.96, relevance: 0.94, cost: 0.0038 },
];

interface AnalyticsOverviewProps {
  onOpenNewJobModal: () => void;
}

export const AnalyticsOverview: React.FC<AnalyticsOverviewProps> = ({
  onOpenNewJobModal,
}) => {
  return (
    <div className="space-y-8">
      {/* Hero Header Banner */}
      <section className="space-y-3 max-w-3xl">
        <motion.div
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="flex items-center gap-2 text-xs font-semibold text-neutral-400 uppercase tracking-widest"
        >
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
          Automated Quality System & Analytics
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.1 }}
          className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4"
        >
          <h1 className="text-4xl sm:text-5xl font-light tracking-tight text-neutral-900 leading-tight">
            L'évaluation LLM, <br />
            <span className="font-semibold italic">sans le bruit.</span>
          </h1>

          <button
            onClick={onOpenNewJobModal}
            className="bg-black hover:bg-neutral-800 text-white rounded-full px-5 py-2.5 text-xs font-medium transition-all duration-200 flex items-center gap-2 shadow-lg shadow-black/10 cursor-pointer"
          >
            <Sparkles className="w-4 h-4 fill-white" />
            <span>Exécuter un Test / Dataset</span>
          </button>
        </motion.div>
      </section>

      {/* KPI Grid Cards */}
      <section className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[
          {
            label: "Faithfulness Score",
            value: "96.0%",
            change: "+2.4%",
            sub: "Anti-hallucination Engine",
            icon: ShieldCheck,
          },
          {
            label: "Answer Relevance",
            value: "0.94",
            change: "+0.05",
            sub: "Cosine Similarity Avg",
            icon: Target,
          },
          {
            label: "Latency P95",
            value: "412ms",
            change: "-18ms",
            sub: "FastAPI Async Pipeline",
            icon: Zap,
          },
          {
            label: "Total LLM Budget",
            value: "$0.048",
            change: "+$0.008",
            sub: "1,482 Prompts Executed",
            icon: DollarSign,
          },
        ].map((kpi, idx) => {
          const IconComponent = kpi.icon;
          return (
            <motion.div
              key={idx}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.1 + idx * 0.05 }}
              className={`${GLASS_CARD} p-6 flex flex-col justify-between h-44`}
            >
              <div className="flex justify-between items-start">
                <span className="text-xs font-medium text-neutral-500 uppercase tracking-wider">
                  {kpi.label}
                </span>
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-black/5 text-black flex items-center gap-1">
                  <TrendingUp className="w-3 h-3 text-emerald-600" />
                  {kpi.change}
                </span>
              </div>
              <div>
                <div className="text-4xl font-light tracking-tight text-neutral-900 mb-1 flex items-baseline justify-between">
                  <span>{kpi.value}</span>
                  <IconComponent className="w-5 h-5 text-neutral-300 stroke-[1.5]" />
                </div>
                <div className="text-[11px] text-neutral-400 font-medium">{kpi.sub}</div>
              </div>
            </motion.div>
          );
        })}
      </section>

      {/* Analytics Recharts Grid */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Main Score Area Chart */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.3 }}
          className={`lg:col-span-8 ${GLASS_CARD} p-8 space-y-6`}
        >
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-lg font-medium tracking-tight text-neutral-900">
                Évolution des Scores RAG
              </h3>
              <p className="text-xs text-neutral-400 font-medium mt-0.5">
                Historique comparatif de la Fidélité et de la Pertinence.
              </p>
            </div>
            <div className="flex items-center gap-4 text-xs font-medium">
              <span className="flex items-center gap-1.5 text-neutral-900">
                <span className="h-2 w-2 rounded-full bg-black" /> Faithfulness
              </span>
              <span className="flex items-center gap-1.5 text-neutral-500">
                <span className="h-2 w-2 rounded-full bg-neutral-400" /> Relevance
              </span>
            </div>
          </div>

          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={TREND_DATA}>
                <defs>
                  <linearGradient id="colorFaith" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#000000" stopOpacity={0.15} />
                    <stop offset="95%" stopColor="#000000" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                <XAxis dataKey="epoch" stroke="#a3a3a3" tick={{ fontSize: 11 }} />
                <YAxis domain={[0.5, 1.0]} stroke="#a3a3a3" tick={{ fontSize: 11 }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#ffffff",
                    borderColor: "rgba(0,0,0,0.08)",
                    borderRadius: "16px",
                    boxShadow: "0 8px 32px rgba(0,0,0,0.08)",
                    color: "#000",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="faithfulness"
                  stroke="#000000"
                  strokeWidth={2.5}
                  fillOpacity={1}
                  fill="url(#colorFaith)"
                />
                <Area
                  type="monotone"
                  dataKey="relevance"
                  stroke="#a3a3a3"
                  strokeWidth={2}
                  strokeDasharray="4 4"
                  fill="none"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </motion.div>

        {/* Cost & Tokens Bar Chart */}
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.35 }}
          className={`lg:col-span-4 ${GLASS_CARD} p-8 flex flex-col justify-between space-y-6`}
        >
          <div>
            <h3 className="text-lg font-medium tracking-tight text-neutral-900">Coût par Version</h3>
            <p className="text-xs text-neutral-400 font-medium mt-0.5">
              Consommation tarifaire cumulée.
            </p>
            <div className="h-60 w-full mt-4">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={TREND_DATA}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis dataKey="epoch" stroke="#a3a3a3" tick={{ fontSize: 10 }} />
                  <YAxis stroke="#a3a3a3" tick={{ fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#ffffff",
                      borderColor: "rgba(0,0,0,0.08)",
                      borderRadius: "16px",
                    }}
                  />
                  <Bar dataKey="cost" fill="#171717" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
          <div className="text-xs text-neutral-400 border-t border-black/5 pt-3 flex justify-between font-medium">
            <span>gpt-4o-mini</span>
            <span className="text-black font-semibold">$0.0038 / job</span>
          </div>
        </motion.div>
      </section>
    </div>
  );
};
