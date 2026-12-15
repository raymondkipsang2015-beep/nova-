import { useCallback, useEffect, useState } from 'react';
import { BookOpen, Code2, Cpu, Database, MessageSquare, RotateCcw, Server } from 'lucide-react';
import { novaApi } from './api';
import { ApiAndTestsView } from './components/ApiAndTestsView';
import { ArchitectureView } from './components/ArchitectureView';
import { CodingView } from './components/CodingView';
import { ConsoleView, type ChatTurn } from './components/ConsoleView';
import { MemoryView } from './components/MemoryView';
import type { MemorySnapshot, NovaMode, NovaStatus, ReasoningLevel } from './types';

type NavSection = 'console' | 'memory' | 'coding' | 'api' | 'architecture';

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: typeof MessageSquare }> = [
  { id: 'console', label: 'Reasoning Console', icon: MessageSquare },
  { id: 'memory', label: 'Memory & Learning', icon: Database },
  { id: 'coding', label: 'Coding Sandbox', icon: Code2 },
  { id: 'api', label: 'API & Tests', icon: Server },
  { id: 'architecture', label: 'Architecture', icon: BookOpen },
];

export default function App() {
  const [section, setSection] = useState<NavSection>('console');
  const [conversationId, setConversationId] = useState<string>('workbench_default');
  const [mode, setMode] = useState<NovaMode>('online');
  const [reasoningLevel, setReasoningLevel] = useState<ReasoningLevel>('NORMAL');
  const [status, setStatus] = useState<NovaStatus | null>(null);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [selectedTurnId, setSelectedTurnId] = useState<string | null>(null);
  const [queryLoading, setQueryLoading] = useState(false);

  const [memorySnapshot, setMemorySnapshot] = useState<MemorySnapshot | null>(null);
  const [memoryLoading, setMemoryLoading] = useState(false);
  const [errorBanner, setErrorBanner] = useState('');

  const refreshStatusAndMemory = useCallback(async (convId: string) => {
    setMemoryLoading(true);
    try {
      const [st, mem] = await Promise.all([novaApi.getStatus(), novaApi.getMemory(convId)]);
      setStatus(st);
      setMode(st.mode);
      if (st.reasoning_level) {
        setReasoningLevel(st.reasoning_level);
      }
      setMemorySnapshot(mem);
      if (mem.history.length > 0) {
        const hydrated: ChatTurn[] = mem.history
          .filter((h) => h.role === 'user' || h.role === 'assistant')
          .map((h) => ({
            id: String(h.id),
            role: h.role as 'user' | 'assistant',
            content: h.content,
            intent: h.intent || undefined,
            reasoning_level: h.trace?.reasoning_level,
            evidence_status: h.evidence_status || undefined,
            confidence:
              h.trace?.reflection?.adjusted_confidence ??
              h.trace?.reasoning?.confidence ??
              h.trace?.research?.confidence ??
              undefined,
            latency_ms: h.trace?.latency_ms,
            mode: h.trace?.mode,
            trace: h.trace,
          }));
        setTurns(hydrated);
      }
    } catch (err) {
      setErrorBanner((err as Error).message);
    } finally {
      setMemoryLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshStatusAndMemory(conversationId);
  }, [conversationId, refreshStatusAndMemory]);

  const handleModeSwitch = async (nextMode: NovaMode) => {
    setErrorBanner('');
    try {
      const updated = await novaApi.setMode(nextMode);
      setMode(updated.mode);
      setStatus(updated);
    } catch (err) {
      setErrorBanner((err as Error).message);
    }
  };

  const handleLevelSwitch = async (nextLevel: ReasoningLevel) => {
    setErrorBanner('');
    try {
      const updated = await novaApi.setReasoningLevel(nextLevel);
      setReasoningLevel(updated.reasoning_level);
      setStatus(updated);
    } catch (err) {
      setErrorBanner((err as Error).message);
    }
  };

  const handleSendQuery = async (query: string) => {
    setErrorBanner('');
    const userTurnId = `u_${Date.now()}`;
    setTurns((prev) => [...prev, { id: userTurnId, role: 'user', content: query }]);
    setQueryLoading(true);
    try {
      const resp = await novaApi.query(query, conversationId, mode, reasoningLevel);
      const assistantTurnId = `a_${Date.now()}`;
      const newTurn: ChatTurn = {
        id: assistantTurnId,
        role: 'assistant',
        content: resp.answer,
        queryText: query,
        intent: resp.intent,
        reasoning_level: resp.reasoning_level,
        evidence_status: resp.evidence_status,
        confidence: resp.confidence,
        latency_ms: resp.latency_ms,
        mode: resp.mode,
        trace: resp.trace,
      };
      setTurns((prev) => [...prev, newTurn]);
      setSelectedTurnId(assistantTurnId);
      const [mem, st] = await Promise.all([novaApi.getMemory(conversationId), novaApi.getStatus()]);
      setMemorySnapshot(mem);
      setStatus(st);
    } catch (err) {
      setErrorBanner((err as Error).message);
    } finally {
      setQueryLoading(false);
    }
  };

  const handleNewSession = () => {
    const nextId = `session_${Date.now().toString(36)}`;
    setTurns([]);
    setSelectedTurnId(null);
    setConversationId(nextId);
  };

  const activeNav = NAV_ITEMS.find((n) => n.id === section);

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col lg:flex-row">
      {/* Sidebar Navigation */}
      <aside className="w-full lg:w-64 bg-white border-b lg:border-b-0 lg:border-r border-slate-200 flex flex-col shrink-0">
        <div className="h-16 px-6 border-b border-slate-200 flex items-center gap-2.5">
          <Cpu className="w-5 h-5 text-blue-700 shrink-0" aria-hidden="true" />
          <span className="text-lg font-bold tracking-tight text-slate-900 whitespace-nowrap">NOVA AI</span>
        </div>

        <nav className="p-3 space-y-1 flex-1" aria-label="Workbench navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = section === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setSection(item.id)}
                className={`w-full flex items-center gap-3 px-3 py-2.5 text-sm font-medium rounded-lg transition-colors whitespace-nowrap ${
                  active
                    ? 'bg-blue-50 text-blue-700'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* Provider & Memory Summary */}
        <div className="p-4 border-t border-slate-200 text-xs text-slate-600 space-y-2">
          <div className="font-semibold text-slate-800">Active Engine Configuration</div>
          <div className="flex items-center justify-between">
            <span>Model ID</span>
            <span className="font-mono text-slate-900">nova-1</span>
          </div>
          <div className="flex items-center justify-between">
            <span>Reasoning Depth</span>
            <span className="font-mono text-slate-900">{reasoningLevel}</span>
          </div>
          <div className="flex items-center justify-between">
            <span>Knowledge Facts</span>
            <span className="font-mono tabular-nums text-slate-900">
              {status?.memory.active_knowledge_triples ?? 0}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>Learned Procedures</span>
            <span className="font-mono tabular-nums text-slate-900">
              {status?.memory.learned_procedures ?? 0}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span>Travelly API</span>
            <span className="font-mono text-slate-900">
              {status?.providers.travelly.configured ? 'configured' : 'unconfigured'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar Contract */}
        <header className="h-16 bg-white border-b border-slate-200 px-6 flex items-center justify-between gap-6">
          <div className="text-sm font-medium text-slate-600 whitespace-nowrap truncate">
            <span>NOVA Workbench</span>
            <span className="mx-2 text-slate-400">/</span>
            <span className="text-slate-900 font-semibold">{activeNav?.label}</span>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-lg" role="group" aria-label="Connectivity mode">
              <button
                type="button"
                onClick={() => handleModeSwitch('online')}
                className={`px-3 py-1 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                  mode === 'online' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Online
              </button>
              <button
                type="button"
                onClick={() => handleModeSwitch('offline')}
                className={`px-3 py-1 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                  mode === 'offline' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Offline
              </button>
            </div>

            <button
              type="button"
              onClick={handleNewSession}
              className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>New Session</span>
            </button>
          </div>
        </header>

        {/* Viewport */}
        <main className="flex-1 p-6 max-w-[1440px] w-full mx-auto space-y-6">
          {errorBanner && (
            <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-800 flex items-center justify-between">
              <span>{errorBanner}</span>
              <button
                type="button"
                onClick={() => setErrorBanner('')}
                className="font-medium underline ml-4 whitespace-nowrap"
              >
                Dismiss
              </button>
            </div>
          )}

          {section === 'console' && (
            <ConsoleView
              turns={turns}
              selectedTurnId={selectedTurnId}
              onSelectTurn={setSelectedTurnId}
              onSendQuery={handleSendQuery}
              onSubmitCorrection={async (payload) => {
                await novaApi.submitCorrection(payload);
                await refreshStatusAndMemory(conversationId);
              }}
              isLoading={queryLoading}
              mode={mode}
              reasoningLevel={reasoningLevel}
              onChangeReasoningLevel={handleLevelSwitch}
            />
          )}

          {section === 'memory' && (
            <MemoryView
              snapshot={memorySnapshot}
              isLoading={memoryLoading}
              onRefresh={() => refreshStatusAndMemory(conversationId)}
              onAddFact={async (fact) => {
                const res = await novaApi.addFact(fact);
                await refreshStatusAndMemory(conversationId);
                return res;
              }}
              onDeleteFact={async (id) => {
                await novaApi.deleteFact(id);
                await refreshStatusAndMemory(conversationId);
              }}
            />
          )}

          {section === 'coding' && <CodingView />}

          {section === 'api' && <ApiAndTestsView />}

          {section === 'architecture' && <ArchitectureView />}
        </main>
      </div>
    </div>
  );
}
