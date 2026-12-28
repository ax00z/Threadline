import type { DateOrder, UploadResponse } from './types';

export async function uploadFile(file: File, dateOrder: DateOrder = 'auto'): Promise<UploadResponse> {
	const form = new FormData();
	form.append('file', file);
	form.append('date_order', dateOrder);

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
// Keyword Watchlist
// ---------------------------------------------------------------------------
export interface WatchlistHit {
	index: number;
	sender: string;
	timestamp: string;
	body: string;
	matched_keywords: string[];
}

export async function getWatchlist(): Promise<{ keywords: string[] }> {
	const res = await fetch('/api/watchlist');
	if (!res.ok) throw new Error('Failed to fetch watchlist');
	return res.json();
}

export async function setWatchlist(keywords: string[]): Promise<{ keywords: string[]; count: number }> {
	const res = await fetch('/api/watchlist', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ keywords })
	});
	if (!res.ok) throw new Error('Failed to update watchlist');
	return res.json();
}
