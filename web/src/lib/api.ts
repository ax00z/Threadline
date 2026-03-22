import type { UploadResponse, SemanticResult } from './types';

export async function uploadFile(file: File): Promise<UploadResponse> {
	const form = new FormData();
	form.append('file', file);

	const res = await fetch('/api/upload', {
		method: 'POST',
		body: form
	});

	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || 'Upload failed');
	}

	return res.json();
}

export interface QueryResult {
	columns: string[];
	rows: (string | null)[][];
	row_count: number;
	error?: string;
}

export async function runQuery(sql: string): Promise<QueryResult> {
	const res = await fetch('/api/query', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ sql })
	});

	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: res.statusText }));
		throw new Error(err.detail || 'Query failed');
	}

	return res.json();
}

// ---------------------------------------------------------------------------
// NER Label Management (Phase 7A)
// ---------------------------------------------------------------------------
export async function getNerLabels(): Promise<{ default: string[]; custom: string[] }> {
	const res = await fetch('/api/ner/labels');
	if (!res.ok) throw new Error('Failed to fetch NER labels');
	return res.json();
}

export async function setNerLabels(labels: string[]): Promise<{ custom: string[] }> {
	const res = await fetch('/api/ner/labels', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ labels })
	});
	if (!res.ok) throw new Error('Failed to set NER labels');
	return res.json();
}

// ---------------------------------------------------------------------------
// Semantic Search (Phase 7B)
// ---------------------------------------------------------------------------
export async function semanticSearch(
	query: string,
	k = 20
): Promise<{ results: SemanticResult[]; query: string }> {
	const res = await fetch('/api/search/semantic', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ query, k })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: 'Search failed' }));
		throw new Error(err.detail || 'Search failed');
	}
	return res.json();
}

export async function findSimilar(
	row_id: number,
	k = 10
): Promise<{ results: SemanticResult[]; source_row_id: number }> {
	const res = await fetch('/api/search/similar', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ row_id, k })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: 'Search failed' }));
		throw new Error(err.detail || 'Search failed');
	}
	return res.json();
}

// ---------------------------------------------------------------------------
// LLM: Summarize / Briefing / Ask (Phase 7C)
// ---------------------------------------------------------------------------
export async function summarize(
	sender?: string,
	maxMessages = 200
): Promise<{ summary: string; sender: string | null }> {
	const res = await fetch('/api/summarize', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ sender: sender || null, max_messages: maxMessages })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: 'Summarize failed' }));
		throw new Error(err.detail || 'Summarize failed');
	}
	return res.json();
}

export async function getSenderBriefing(
	sender: string
): Promise<{ briefing: string; sender: string }> {
	const res = await fetch('/api/briefing', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ sender })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: 'Briefing failed' }));
		throw new Error(err.detail || 'Briefing failed');
	}
	return res.json();
}

export async function askQuestion(
	question: string,
	useSemantic = true
): Promise<{ answer: string; question: string }> {
	const res = await fetch('/api/ask', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ question, use_semantic: useSemantic })
	});
	if (!res.ok) {
		const err = await res.json().catch(() => ({ detail: 'Ask failed' }));
		throw new Error(err.detail || 'Ask failed');
	}
	return res.json();
}
