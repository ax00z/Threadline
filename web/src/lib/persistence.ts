/**
 * Session persistence via IndexedDB (large data) + localStorage (small state).
 * Survives page refresh and accidental tab close.
 */
import type { UploadResponse } from './types';

const DB_NAME = 'threadline';
const DB_VERSION = 1;
const STORE_NAME = 'session';
const DATA_KEY = 'upload-response';

const LS_VIEW = 'threadline-view';
const LS_FILENAME = 'threadline-filename';
const LS_TIMESTAMP = 'threadline-saved-at';

// ---------------------------------------------------------------------------
// IndexedDB helpers
// ---------------------------------------------------------------------------

function openDB(): Promise<IDBDatabase> {
	return new Promise((resolve, reject) => {
		const req = indexedDB.open(DB_NAME, DB_VERSION);
		req.onupgradeneeded = () => {
			const db = req.result;
			if (!db.objectStoreNames.contains(STORE_NAME)) {
				db.createObjectStore(STORE_NAME);
			}
		};
		req.onsuccess = () => resolve(req.result);
		req.onerror = () => reject(req.error);
	});
}

async function idbPut(key: string, value: unknown): Promise<void> {
	const db = await openDB();
	return new Promise((resolve, reject) => {
		const tx = db.transaction(STORE_NAME, 'readwrite');
		tx.objectStore(STORE_NAME).put(value, key);
		tx.oncomplete = () => { db.close(); resolve(); };
		tx.onerror = () => { db.close(); reject(tx.error); };
	});
}

async function idbGet<T>(key: string): Promise<T | undefined> {
	const db = await openDB();
	return new Promise((resolve, reject) => {
		const tx = db.transaction(STORE_NAME, 'readonly');
		const req = tx.objectStore(STORE_NAME).get(key);
		req.onsuccess = () => { db.close(); resolve(req.result as T | undefined); };
		req.onerror = () => { db.close(); reject(req.error); };
	});
}

async function idbDelete(key: string): Promise<void> {
	const db = await openDB();
	return new Promise((resolve, reject) => {
		const tx = db.transaction(STORE_NAME, 'readwrite');
		tx.objectStore(STORE_NAME).delete(key);
		tx.oncomplete = () => { db.close(); resolve(); };
		tx.onerror = () => { db.close(); reject(tx.error); };
	});
}

// ---------------------------------------------------------------------------
// Public API
// ---------------------------------------------------------------------------

export interface SavedSession {
	data: UploadResponse;
	fileName: string;
	savedAt: number;
}

/**
 * Save the current analysis session. Call after a successful upload.
 */
export async function saveSession(data: UploadResponse, fileName: string): Promise<void> {
	try {
		await idbPut(DATA_KEY, data);
		localStorage.setItem(LS_VIEW, 'parsed');
		localStorage.setItem(LS_FILENAME, fileName);
		localStorage.setItem(LS_TIMESTAMP, String(Date.now()));
	} catch {
		// Storage full or unavailable — fail silently, user just won't have restore
	}
}

/**
 * Restore a previously saved session, if one exists.
 * Returns null if nothing is cached or the cache is stale (>24h).
 */
export async function restoreSession(): Promise<SavedSession | null> {
	try {
		const view = localStorage.getItem(LS_VIEW);
		const fileName = localStorage.getItem(LS_FILENAME);
		const savedAt = Number(localStorage.getItem(LS_TIMESTAMP) || '0');

		if (view !== 'parsed' || !fileName || !savedAt) return null;

		// Expire after 24 hours to prevent stale data buildup
		const MAX_AGE_MS = 24 * 60 * 60 * 1000;
		if (Date.now() - savedAt > MAX_AGE_MS) {
			await clearSession();
			return null;
		}

		const data = await idbGet<UploadResponse>(DATA_KEY);
		if (!data) {
			clearSessionLocalStorage();
			return null;
		}

		return { data, fileName, savedAt };
	} catch {
		return null;
	}
}

/**
 * Clear all saved session data. Call when user clicks "New file".
 */
export async function clearSession(): Promise<void> {
	clearSessionLocalStorage();
	try {
		await idbDelete(DATA_KEY);
	} catch {
		// IndexedDB unavailable — ignore
	}
}

function clearSessionLocalStorage() {
	localStorage.removeItem(LS_VIEW);
	localStorage.removeItem(LS_FILENAME);
	localStorage.removeItem(LS_TIMESTAMP);
}
