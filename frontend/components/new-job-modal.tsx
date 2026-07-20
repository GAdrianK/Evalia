"use client";

import React, { useState } from "react";
import { X, Sparkles, FileText, Activity } from "lucide-react";
import { launchDatasetGenJob, launchEvaluationJob } from "@/lib/api";

const GLASS_CARD =
  "bg-white/90 backdrop-blur-2xl border border-black/5 shadow-2xl rounded-3xl overflow-hidden";

interface NewJobModalProps {
  isOpen: boolean;
  onClose: () => void;
  onJobLaunched: (jobId: string) => void;
}

export const NewJobModal: React.FC<NewJobModalProps> = ({
  isOpen,
  onClose,
  onJobLaunched,
}) => {
  const [activeTab, setActiveTab] = useState<"evaluation" | "dataset">("evaluation");
  const [loading, setLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [question, setQuestion] = useState<string>(
    "Quelles sont les conditions de retour du produit X ?"
  );
  const [context, setContext] = useState<string>(
    "Le produit X peut être retourné sous 30 jours à compter de la réception avec le reçu original."
  );
  const [answer, setAnswer] = useState<string>(
    "Vous pouvez retourner le produit X dans un délai de 30 jours muni de votre reçu."
  );

  const [docText, setDocText] = useState<string>(
    "Pour installer Nginx sur Linux, utilisez apt-get install nginx. La configuration se trouve dans /etc/nginx/sites-available/."
  );
  const [numItems, setNumItems] = useState<number>(3);
  const [mutationProb, setMutationProb] = useState<number>(0.6);

  if (!isOpen) return null;

  const handleLaunchEvaluation = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await launchEvaluationJob({
        items: [
          {
            question: question.trim(),
            context: [context.trim()],
            answer: answer.trim(),
          },
        ],
      });
      onJobLaunched(res.job_id);
      onClose();
    } catch (err: any) {
      setErrorMsg(err.message || "Erreur lors du lancement.");
    } finally {
      setLoading(false);
    }
  };

  const handleLaunchDatasetGen = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setErrorMsg(null);
    try {
      const res = await launchDatasetGenJob({
        document_text: docText.trim(),
        num_items: numItems,
        mutation_probability: mutationProb,
      });
      onJobLaunched(res.job_id);
      onClose();
    } catch (err: any) {
      setErrorMsg(err.message || "Erreur lors de la génération.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/30 backdrop-blur-md">
      <div className={`w-full max-w-2xl ${GLASS_CARD}`}>
        {/* Header */}
        <div className="flex items-center justify-between p-6 border-b border-black/5">
          <h3 className="text-lg font-medium text-neutral-900 flex items-center gap-2">
            <Sparkles className="w-5 h-5" />
            Lancer un Nouveau Test
          </h3>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-neutral-100 text-neutral-400 hover:text-black transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Tab Switcher */}
        <div className="flex border-b border-black/5 bg-neutral-50/50">
          <button
            onClick={() => setActiveTab("evaluation")}
            className={`flex-1 py-3 px-4 text-xs font-semibold uppercase tracking-wider flex items-center justify-center gap-2 border-b-2 transition-all ${
              activeTab === "evaluation"
                ? "border-black text-black bg-white"
                : "border-transparent text-neutral-400 hover:text-black"
            }`}
          >
            <Activity className="w-4 h-4" /> Évaluation LLM
          </button>
          <button
            onClick={() => setActiveTab("dataset")}
            className={`flex-1 py-3 px-4 text-xs font-semibold uppercase tracking-wider flex items-center justify-center gap-2 border-b-2 transition-all ${
              activeTab === "dataset"
                ? "border-black text-black bg-white"
                : "border-transparent text-neutral-400 hover:text-black"
            }`}
          >
            <FileText className="w-4 h-4" /> Dataset Evol-Instruct
          </button>
        </div>

        {/* Form Body */}
        <div className="p-6">
          {errorMsg && (
            <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-xs font-medium">
              {errorMsg}
            </div>
          )}

          {activeTab === "evaluation" ? (
            <form onSubmit={handleLaunchEvaluation} className="space-y-4 text-xs">
              <div>
                <label className="block text-neutral-700 font-semibold mb-1">
                  User Query (Question)
                </label>
                <input
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  className="w-full bg-neutral-100/80 border border-black/5 rounded-xl p-3 text-black focus:outline-none focus:border-black font-medium"
                  required
                />
              </div>

              <div>
                <label className="block text-neutral-700 font-semibold mb-1">
                  Retrieved Context (Chunk)
                </label>
                <textarea
                  rows={3}
                  value={context}
                  onChange={(e) => setContext(e.target.value)}
                  className="w-full bg-neutral-100/80 border border-black/5 rounded-xl p-3 text-black focus:outline-none focus:border-black font-medium"
                  required
                />
              </div>

              <div>
                <label className="block text-neutral-700 font-semibold mb-1">
                  Generated Answer
                </label>
                <textarea
                  rows={3}
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  className="w-full bg-neutral-100/80 border border-black/5 rounded-xl p-3 text-black focus:outline-none focus:border-black font-medium"
                  required
                />
              </div>

              <div className="pt-2 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-full text-neutral-500 hover:text-black"
                >
                  Annuler
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="px-5 py-2.5 rounded-full bg-black text-white text-xs font-medium hover:bg-neutral-800 transition disabled:opacity-50 cursor-pointer shadow-md"
                >
                  {loading ? "Lancement..." : "Lancer l'Évaluation"}
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleLaunchDatasetGen} className="space-y-4 text-xs">
              <div>
                <label className="block text-neutral-700 font-semibold mb-1">
                  Document Source (Markdown / Texte)
                </label>
                <textarea
                  rows={5}
                  value={docText}
                  onChange={(e) => setDocText(e.target.value)}
                  className="w-full bg-neutral-100/80 border border-black/5 rounded-xl p-3 text-black focus:outline-none focus:border-black font-mono text-[11px]"
                  required
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-neutral-700 font-semibold mb-1">
                    Nombre d'items (1-20)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    value={numItems}
                    onChange={(e) => setNumItems(parseInt(e.target.value))}
                    className="w-full bg-neutral-100/80 border border-black/5 rounded-xl p-2.5 text-black font-medium"
                  />
                </div>
                <div>
                  <label className="block text-neutral-700 font-semibold mb-1">
                    Mutation Evol-Instruct Probabilty
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0.0"
                    max="1.0"
                    value={mutationProb}
                    onChange={(e) => setMutationProb(parseFloat(e.target.value))}
                    className="w-full bg-neutral-100/80 border border-black/5 rounded-xl p-2.5 text-black font-medium"
                  />
                </div>
              </div>

              <div className="pt-2 flex justify-end gap-3">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 rounded-full text-neutral-500 hover:text-black"
                >
                  Annuler
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="px-5 py-2.5 rounded-full bg-black text-white text-xs font-medium hover:bg-neutral-800 transition disabled:opacity-50 cursor-pointer shadow-md"
                >
                  {loading ? "Génération..." : "Générer le Dataset"}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
