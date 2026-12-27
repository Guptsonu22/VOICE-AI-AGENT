import React, { useEffect, useState } from "react";
import { AlertOctagon, BookOpen, CheckCircle2, Search } from "lucide-react";
import { LoadingSkeleton } from "../components/LoadingSkeleton";
import { api } from "../services/api";
import type { Customer, RAGAnswerResult, RAGChunk } from "../types";

interface RagKnowledgePageProps {
  customers: Customer[];
  onDataMutated: () => void;
}

const SAMPLE_QUESTIONS = [
  "How much will the repair cost?",
  "What is the standard inspection visit fee?",
  "Do you repair televisions or laptops?",
  "What is your cancellation policy?",
  "What should I do if there is a burning smell?",
];

export const RagKnowledgePage: React.FC<RagKnowledgePageProps> = ({
  customers,
  onDataMutated,
}) => {
  const [question, setQuestion] = useState("How much will the repair cost?");
  const [customerId, setCustomerId] = useState("C002");
  const [result, setResult] = useState<RAGAnswerResult | null>(null);
  const [sources, setSources] = useState<Array<{ filename: string; title: string; content: string }>>([]);
  const [chunks, setChunks] = useState<RAGChunk[]>([]);
  const [docsLoading, setDocsLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setDocsLoading(true);
    api
      .getRagDocuments()
      .then((res) => {
        setSources(res.sources);
        setChunks(res.chunks);
      })
      .catch((e) => {
        setError(e instanceof Error ? e.message : "Failed to load RAG documents");
      })
      .finally(() => setDocsLoading(false));
  }, []);

  const handleSearch = async (qText?: string) => {
    const query = (qText ?? question).trim();
    if (!query) return;
    if (qText) setQuestion(qText);
    setBusy(true);
    setError(null);
    try {
      const res = await api.queryRag({
        question: query,
        customer_id: customerId || undefined,
        top_k: 3,
      });
      setResult(res);
      onDataMutated();
    } catch (e) {
      setError(e instanceof Error ? e.message : "RAG query failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 animate-panel-enter">
      <div>
        <p className="text-xs font-mono-code uppercase tracking-widest text-tealSignal font-semibold">
          LangChain Vector Retrieval • Anti-Hallucination Guardrail
        </p>
        <h1 className="text-2xl font-display font-bold text-ink">
          RAG Knowledge Base &amp; Grounded Q&amp;A
        </h1>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
          {error}
        </div>
      )}

      <div className="bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-4">
        <div className="flex flex-col md:flex-row gap-2.5">
          <select
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
            className="px-3 py-2.5 rounded-lg border border-[#D4CFC3] bg-[#FAF9F5] text-sm font-medium md:w-64"
          >
            <option value="">Standalone KB Search</option>
            {customers.slice(0, 10).map((c) => (
              <option key={c.customer_id} value={c.customer_id}>
                {c.customer_id} — {c.name}
              </option>
            ))}
          </select>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") void handleSearch();
            }}
            placeholder="Ask a repair FAQ or pricing question..."
            className="flex-1 px-3.5 py-2.5 rounded-lg border border-[#D4CFC3] text-sm focus:outline-none focus:ring-2 focus:ring-tealSignal"
          />
          <button
            onClick={() => void handleSearch()}
            disabled={busy || !question.trim()}
            className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-lg bg-tealSignal hover:bg-teal-800 disabled:opacity-50 text-white text-sm font-medium"
          >
            <Search className="w-4 h-4" />
            {busy ? "Retrieving..." : "Ask RAG Agent"}
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_QUESTIONS.map((sq) => (
            <button
              key={sq}
              onClick={() => void handleSearch(sq)}
              className="px-3 py-1.5 rounded-lg bg-[#F4F3EE] hover:bg-[#E7E3D9] border border-[#D4CFC3] text-xs font-medium text-ink"
            >
              {sq}
            </button>
          ))}
        </div>
      </div>

      {result && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-6 bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-display font-semibold text-base text-ink">Generated Answer</h2>
              {result.escalated_to_human ? (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-red-50 border border-red-200 text-red-800 text-xs font-mono-code">
                  <AlertOctagon className="w-3.5 h-3.5" />
                  ESCALATED TO HUMAN
                </span>
              ) : (
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-mono-code">
                  <CheckCircle2 className="w-3.5 h-3.5" />
                  GROUNDED IN KB
                </span>
              )}
            </div>

            <div className="p-4 rounded-xl bg-[#F8F7F4] border border-[#E5E1D8] text-sm leading-relaxed text-ink">
              {result.answer}
            </div>

            {result.escalated_to_human && (
              <div className="p-3.5 rounded-lg bg-amber-50 border border-amber-300 text-xs text-amber-950 space-y-1">
                <div className="font-semibold">
                  Zero-Hallucination Guardrail Triggered
                </div>
                <p>
                  Exact repair pricing or policy was not confirmed in the knowledge base. A human handoff record
                  {result.human_handoff?.handoff_id ? ` (${result.human_handoff.handoff_id})` : ""} has been created.
                </p>
              </div>
            )}
          </div>

          <div className="lg:col-span-6 bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-3">
            <h2 className="font-display font-semibold text-base text-ink">
              Retrieved Context Chunks ({result.retrieved_context.length})
            </h2>
            <div className="space-y-2.5 max-h-72 overflow-y-auto">
              {result.retrieved_context.map((chunk) => (
                <div
                  key={chunk.chunk_id}
                  className="p-3 rounded-lg bg-[#FAF9F5] border border-[#E5E1D8] space-y-1"
                >
                  <div className="flex items-center justify-between text-[11px] font-mono-code text-slate-500">
                    <span>
                      {chunk.chunk_id} • {chunk.source}
                    </span>
                    {chunk.score !== undefined && <span>score: {chunk.score}</span>}
                  </div>
                  <p className="text-xs text-slate-700 whitespace-pre-line">{chunk.content}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Source Knowledge Base Documents */}
      {docsLoading ? (
        <LoadingSkeleton label="Loading FAQ and price list documents..." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {sources.map((src) => (
          <div key={src.filename} className="bg-white rounded-xl border border-[#DEDAD0] p-5 space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-tealSignal" />
                <h3 className="font-display font-semibold text-sm text-ink">
                  {src.title} ({src.filename})
                </h3>
              </div>
              <span className="text-xs font-mono-code text-slate-400">
                {chunks.filter((c) => c.source === src.filename).length} chunks
              </span>
            </div>
            <pre className="p-3.5 rounded-lg bg-[#F8F7F4] border border-[#EBE8DF] text-xs text-slate-700 whitespace-pre-wrap max-h-72 overflow-y-auto font-sans leading-relaxed">
              {src.content}
            </pre>
          </div>
        ))}
        </div>
      )}
    </div>
  );
};
