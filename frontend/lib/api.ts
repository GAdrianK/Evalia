/**
 * API client layer connecting Next.js dashboard to FastAPI backend.
 */

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export interface EvaluationInputPayload {
  question: string;
  context: string[] | string;
  answer: string;
}

export interface LaunchEvaluationPayload {
  items: EvaluationInputPayload[];
}

export interface LaunchDatasetGenPayload {
  document_text: string;
  source_name?: string;
  num_items?: number;
  mutation_probability?: number;
}

export interface JobCreatedResponse {
  job_id: string;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";
  message: string;
}

export interface StatementVerdict {
  statement: string;
  verdict: boolean;
  reason: string;
}

export interface RetroQuestionSim {
  generated_question: string;
  cosine_similarity: number;
}

export interface MetricResult {
  name: string;
  score: number;
  reasoning: any;
  latency_seconds: number;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
}

export interface SingleEvaluationResult {
  input: {
    question: string;
    context: string[] | string;
    answer: string;
  };
  metrics: Record<string, MetricResult>;
  overall_score: number;
  total_latency_seconds: number;
  total_tokens: number;
  total_cost_usd: number;
}

export interface JobStatusResponse {
  job_id: string;
  job_type: "EVALUATION" | "DATASET_GENERATION";
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";
  progress: number;
  total_items: number;
  processed_items: number;
  cost_usd: number;
  created_at: string;
  completed_at?: string;
  error_message?: string;
  result?: SingleEvaluationResult[] | any;
}

/** Launch asynchronous evaluation job */
export async function launchEvaluationJob(payload: LaunchEvaluationPayload): Promise<JobCreatedResponse> {
  const res = await fetch(`${API_BASE_URL}/evaluations/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Failed to launch evaluation: ${res.statusText}`);
  }
  return res.json();
}

/** Launch asynchronous dataset generation job */
export async function launchDatasetGenJob(payload: LaunchDatasetGenPayload): Promise<JobCreatedResponse> {
  const res = await fetch(`${API_BASE_URL}/datasets/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    throw new Error(`Failed to launch dataset generation: ${res.statusText}`);
  }
  return res.json();
}

/** Poll status for a given job ID */
export async function fetchJobStatus(jobId: string): Promise<JobStatusResponse> {
  const res = await fetch(`${API_BASE_URL}/evaluations/status/${jobId}`);
  if (!res.ok) {
    throw new Error(`Failed to fetch job status: ${res.statusText}`);
  }
  return res.json();
}
