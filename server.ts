import 'dotenv/config';
import express from 'express';
import type { Request, Response } from 'express';
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PORT = Number(process.env.PORT || 3000);
const DB_PATH = process.env.NOVA_DB_PATH || path.join(__dirname, 'data', 'nova_memory.db');
let currentMode: 'online' | 'offline' =
  (process.env.NOVA_MODE || 'online').toLowerCase() === 'offline' ? 'offline' : 'online';
type ReasoningLevel = 'FAST' | 'NORMAL' | 'DEEP' | 'EXPERT';
let currentReasoningLevel: ReasoningLevel = 'NORMAL';

interface BridgeResult<T = unknown> {
  ok: boolean;
  result?: T;
  error?: string;
}

function callNovaBridge<T = unknown>(payload: Record<string, unknown>): Promise<T> {
  return new Promise((resolve, reject) => {
    const child = spawn('python3', ['-m', 'nova_core.bridge'], {
      cwd: __dirname,
      env: {
        ...process.env,
        NOVA_MODE: currentMode,
        NOVA_REASONING_LEVEL: currentReasoningLevel,
        NOVA_DB_PATH: DB_PATH,
      },
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    let stdout = '';
    let stderr = '';

    child.stdout.on('data', (chunk: Buffer) => {
      stdout += chunk.toString('utf-8');
    });
    child.stderr.on('data', (chunk: Buffer) => {
      stderr += chunk.toString('utf-8');
    });
    child.on('error', (err: Error) => {
      reject(new Error(`Failed to invoke nova_core.bridge: ${err.message}`));
    });
    child.on('close', (code: number | null) => {
      if (code !== 0 && !stdout.trim()) {
        reject(new Error(stderr.trim() || `Python bridge exited with code ${code}`));
        return;
      }
      try {
        const parsed = JSON.parse(stdout.trim()) as BridgeResult<T>;
        if (!parsed.ok) {
          reject(new Error(parsed.error || 'Unknown NOVA core error'));
          return;
        }
        resolve(parsed.result as T);
      } catch (err) {
        reject(new Error(`Invalid JSON from NOVA bridge: ${(err as Error).message} (${stdout.slice(0, 200)})`));
      }
    });

    child.stdin.write(
      JSON.stringify({
        ...payload,
        mode: payload.mode || currentMode,
        reasoning_level: payload.reasoning_level || currentReasoningLevel,
        db_path: DB_PATH,
      }),
    );
    child.stdin.end();
  });
}

async function createServer() {
  const app = express();
  app.use(express.json({ limit: '1mb' }));

  // ------------------------------------------------------------------
  // OpenAI-Compatible API Endpoints (Model: nova-1)
  // ------------------------------------------------------------------
  app.get('/v1/models', (_req: Request, res: Response) => {
    res.json({
      object: 'list',
      data: [
        {
          id: 'nova-1',
          object: 'model',
          created: 1735689600,
          owned_by: 'nova-independent-intelligence',
        },
      ],
    });
  });

  app.post('/v1/chat/completions', async (req: Request, res: Response) => {
    try {
      const body = (req.body || {}) as {
        model?: string;
        messages?: Array<{ role: string; content: string }>;
        stream?: boolean;
        conversation_id?: string;
        reasoning_level?: ReasoningLevel;
      };
      const model = body.model || 'nova-1';
      if (model !== 'nova-1') {
        res.status(400).json({
          error: {
            message: `Model '${model}' is not available. Only 'nova-1' (NOVA independent computational engine) is served.`,
            type: 'invalid_request_error',
            code: 'model_not_found',
          },
        });
        return;
      }
      const messages = Array.isArray(body.messages) ? body.messages : [];
      const userMsgs = messages.filter((m) => m.role === 'user' && typeof m.content === 'string');
      if (userMsgs.length === 0) {
        res.status(400).json({
          error: {
            message: 'messages must include at least one message with role "user".',
            type: 'invalid_request_error',
          },
        });
        return;
      }

      const novaResp = await callNovaBridge<{
        answer: string;
        conversation_id: string;
        intent: string;
        reasoning_level: string;
        evidence_status: string;
        confidence: number;
        mode: string;
        latency_ms: number;
      }>({
        action: 'chat_completions',
        messages,
        conversation_id: body.conversation_id || 'openai_compat_session',
        reasoning_level: body.reasoning_level || currentReasoningLevel,
      });

      const completionId = `chatcmpl-${crypto.randomBytes(8).toString('hex')}`;
      const created = Math.floor(Date.now() / 1000);
      const lastPrompt = userMsgs[userMsgs.length - 1].content;

      if (body.stream) {
        res.setHeader('Content-Type', 'text/event-stream');
        res.setHeader('Cache-Control', 'no-cache');
        res.setHeader('Connection', 'keep-alive');
        const chunk1 = {
          id: completionId,
          object: 'chat.completion.chunk',
          created,
          model: 'nova-1',
          choices: [{ index: 0, delta: { role: 'assistant', content: novaResp.answer }, finish_reason: null }],
        };
        const chunk2 = {
          id: completionId,
          object: 'chat.completion.chunk',
          created,
          model: 'nova-1',
          choices: [{ index: 0, delta: {}, finish_reason: 'stop' }],
        };
        res.write(`data: ${JSON.stringify(chunk1)}\n\n`);
        res.write(`data: ${JSON.stringify(chunk2)}\n\n`);
        res.write('data: [DONE]\n\n');
        res.end();
        return;
      }

      res.json({
        id: completionId,
        object: 'chat.completion',
        created,
        model: 'nova-1',
        choices: [
          {
            index: 0,
            message: {
              role: 'assistant',
              content: novaResp.answer,
            },
            finish_reason: 'stop',
          },
        ],
        usage: {
          prompt_tokens: lastPrompt.trim().split(/\s+/).length,
          completion_tokens: novaResp.answer.trim().split(/\s+/).length,
          total_tokens:
            lastPrompt.trim().split(/\s+/).length + novaResp.answer.trim().split(/\s+/).length,
        },
        nova_metadata: {
          conversation_id: novaResp.conversation_id,
          intent: novaResp.intent,
          evidence_status: novaResp.evidence_status,
          confidence: novaResp.confidence,
          mode: novaResp.mode,
          latency_ms: novaResp.latency_ms,
        },
      });
    } catch (err) {
      res.status(500).json({
        error: {
          message: (err as Error).message,
          type: 'internal_server_error',
        },
      });
    }
  });

  // ------------------------------------------------------------------
  // NOVA Workbench API Routes
  // ------------------------------------------------------------------
  app.get('/api/nova/status', async (_req: Request, res: Response) => {
    try {
      const status = await callNovaBridge({ action: 'status' });
      res.json(status);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/nova/mode', async (req: Request, res: Response) => {
    const requested = (req.body as { mode?: string })?.mode;
    if (requested === 'online' || requested === 'offline') {
      currentMode = requested;
    }
    try {
      const status = await callNovaBridge({ action: 'status', mode: currentMode });
      res.json(status);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/nova/level', async (req: Request, res: Response) => {
    const requested = ((req.body as { reasoning_level?: string })?.reasoning_level || '').toUpperCase();
    if (requested === 'FAST' || requested === 'NORMAL' || requested === 'DEEP' || requested === 'EXPERT') {
      currentReasoningLevel = requested;
    }
    try {
      const status = await callNovaBridge({ action: 'status', reasoning_level: currentReasoningLevel });
      res.json(status);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/nova/query', async (req: Request, res: Response) => {
    try {
      const { query, conversation_id, mode, reasoning_level } = (req.body || {}) as {
        query?: string;
        conversation_id?: string;
        mode?: 'online' | 'offline';
        reasoning_level?: ReasoningLevel;
      };
      if (!query || !query.trim()) {
        res.status(400).json({ error: 'Query text is required.' });
        return;
      }
      const result = await callNovaBridge({
        action: 'query',
        query: query.trim(),
        conversation_id: conversation_id || 'workbench_default',
        mode: mode || currentMode,
        reasoning_level: reasoning_level || currentReasoningLevel,
      });
      res.json(result);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.get('/api/nova/memory', async (req: Request, res: Response) => {
    try {
      const convId = typeof req.query.conversation_id === 'string' ? req.query.conversation_id : 'workbench_default';
      const snap = await callNovaBridge({ action: 'memory_snapshot', conversation_id: convId });
      res.json(snap);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/nova/memory/facts', async (req: Request, res: Response) => {
    try {
      const body = (req.body || {}) as {
        subject?: string;
        predicate?: string;
        object?: string;
        source_name?: string;
        source_url?: string;
        confidence?: number;
      };
      if (!body.subject?.trim() || !body.predicate?.trim() || !body.object?.trim()) {
        res.status(400).json({ error: 'subject, predicate, and object are required.' });
        return;
      }
      const result = await callNovaBridge({
        action: 'add_fact',
        subject: body.subject.trim(),
        predicate: body.predicate.trim(),
        object: body.object.trim(),
        source_name: body.source_name?.trim() || 'Workbench Manual Entry',
        source_url: body.source_url?.trim() || '',
        confidence: typeof body.confidence === 'number' ? body.confidence : 0.75,
      });
      res.json(result);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.delete('/api/nova/memory/facts/:id', async (req: Request, res: Response) => {
    try {
      const factId = Number(req.params.id);
      if (!Number.isFinite(factId)) {
        res.status(400).json({ error: 'Valid numeric fact ID required.' });
        return;
      }
      const result = await callNovaBridge({ action: 'delete_fact', fact_id: factId });
      res.json(result);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/nova/code/validate', async (req: Request, res: Response) => {
    try {
      const { language, code } = (req.body || {}) as { language?: string; code?: string };
      if (!language || !code) {
        res.status(400).json({ error: 'language and code are required.' });
        return;
      }
      const result = await callNovaBridge({ action: 'validate_code', language, code });
      res.json(result);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/nova/tests/run', async (_req: Request, res: Response) => {
    try {
      const result = await callNovaBridge({ action: 'run_tests' });
      res.json(result);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.get('/api/nova/improvement', async (_req: Request, res: Response) => {
    try {
      const snap = await callNovaBridge({ action: 'improvement_snapshot' });
      res.json(snap);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.post('/api/nova/improvement/correct', async (req: Request, res: Response) => {
    try {
      const body = (req.body || {}) as {
        query_text?: string;
        correction_text?: string;
        subject?: string;
        predicate?: string;
        object?: string;
        evaluation_id?: number;
      };
      if (!body.query_text?.trim() || !body.correction_text?.trim()) {
        res.status(400).json({ error: 'query_text and correction_text are required.' });
        return;
      }
      const result = await callNovaBridge({
        action: 'submit_correction',
        query_text: body.query_text.trim(),
        correction_text: body.correction_text.trim(),
        subject: body.subject?.trim() || '',
        predicate: body.predicate?.trim() || '',
        object: body.object?.trim() || '',
        evaluation_id: body.evaluation_id,
      });
      res.json(result);
    } catch (err) {
      res.status(500).json({ error: (err as Error).message });
    }
  });

  app.get('/api/nova/docs/architecture', (_req: Request, res: Response) => {
    const docPath = path.join(__dirname, 'docs', 'ARCHITECTURE.md');
    if (!fs.existsSync(docPath)) {
      res.status(404).json({ error: 'Architecture document not found.' });
      return;
    }
    res.json({ markdown: fs.readFileSync(docPath, 'utf-8') });
  });

  app.get('/api/nova/docs/reasoning', (_req: Request, res: Response) => {
    const docPath = path.join(__dirname, 'docs', 'REASONING_ENGINE.md');
    if (!fs.existsSync(docPath)) {
      res.status(404).json({ error: 'Reasoning engine document not found.' });
      return;
    }
    res.json({ markdown: fs.readFileSync(docPath, 'utf-8') });
  });

  // ------------------------------------------------------------------
  // Vite Middleware (Dev) or Static Assets (Prod)
  // ------------------------------------------------------------------
  if (process.env.NODE_ENV !== 'production') {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.join(__dirname, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req: Request, res: Response) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`NOVA AI Workbench & OpenAI-compatible server listening on http://0.0.0.0:${PORT}`);
  });
}

createServer().catch((err) => {
  console.error('Failed to start NOVA server:', err);
  process.exit(1);
});
