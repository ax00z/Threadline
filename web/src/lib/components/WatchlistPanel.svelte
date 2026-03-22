<script lang="ts">
	import type { WatchlistHit } from '$lib/types';
	import { setWatchlist } from '$lib/api';

	let {
		hits,
		onupdate
	}: {
		hits: WatchlistHit[];
		onupdate: (keywords: string[]) => void;
	} = $props();

	let collapsed = $state(false);
	let input = $state('');
	let keywords = $state<string[]>([]);
	let saving = $state(false);

	async function addKeyword() {
		const kw = input.trim();
		if (!kw || keywords.includes(kw)) return;
		keywords = [...keywords, kw];
		input = '';
		await syncWatchlist();
	}

	async function removeKeyword(kw: string) {
		keywords = keywords.filter(k => k !== kw);
		await syncWatchlist();
	}

	async function syncWatchlist() {
		saving = true;
		try {
			const res = await setWatchlist(keywords);
			onupdate(res.keywords);
		} catch {
			// silent
		} finally {
			saving = false;
		}
	}

	function handleKeydown(e: KeyboardEvent) {
		if (e.key === 'Enter') {
			e.preventDefault();
			addKeyword();
		}
	}

	function fmtTime(iso: string): string {
		const d = new Date(iso);
		return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) +
			' ' + d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
	}

	interface TextPart { text: string; highlighted: boolean; }

	function splitBody(body: string, matched: string[]): TextPart[] {
		if (matched.length === 0) return [{ text: body, highlighted: false }];
		const escaped = matched.map(kw => kw.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'));
		const re = new RegExp(`(${escaped.join('|')})`, 'gi');
		const parts: TextPart[] = [];
		let last = 0;
		for (const m of body.matchAll(re)) {
			const idx = m.index!;
			if (idx > last) parts.push({ text: body.slice(last, idx), highlighted: false });
			parts.push({ text: m[0], highlighted: true });
			last = idx + m[0].length;
		}
		if (last < body.length) parts.push({ text: body.slice(last), highlighted: false });
		return parts;
	}
</script>

<div class="watchlist-card" class:collapsed>
	<button class="header" onclick={() => collapsed = !collapsed}>
		<span class="toggle">{collapsed ? '>' : 'v'}</span>
		<span class="title">Keyword Watchlist</span>
		{#if hits.length > 0}
			<span class="hit-count">{hits.length} hits</span>
		{/if}
		{#if keywords.length > 0}
			<span class="kw-count">{keywords.length} active</span>
		{/if}
	</button>

	{#if !collapsed}
		<div class="input-row">
			<input
				type="text"
				bind:value={input}
				onkeydown={handleKeydown}
				placeholder="Add keyword to watch..."
			/>
			<button class="btn-add" onclick={addKeyword} disabled={!input.trim() || saving}>+</button>
		</div>

		{#if keywords.length > 0}
			<div class="keyword-list">
				{#each keywords as kw}
					<span class="keyword-tag">
						{kw}
						<button class="tag-remove" onclick={() => removeKeyword(kw)}>x</button>
					</span>
				{/each}
			</div>
		{:else}
			<div class="empty-hint">
				Add keywords to flag matching messages. Useful for tracking specific terms, names, or code words across conversations.
			</div>
		{/if}

		{#if hits.length > 0}
			<div class="hits-area">
				<div class="hits-header">{hits.length} messages flagged</div>
				{#each hits.slice(0, 50) as hit}
					<div class="hit-row">
						<span class="hit-meta">
							<span class="hit-sender">{hit.sender}</span>
							<span class="hit-time">{fmtTime(hit.timestamp)}</span>
						</span>
						<span class="hit-body">{#each splitBody(hit.body, hit.matched_keywords) as part}{#if part.highlighted}<mark>{part.text}</mark>{:else}{part.text}{/if}{/each}</span>
						<span class="hit-tags">
							{#each hit.matched_keywords as kw}
								<span class="match-tag">{kw}</span>
							{/each}
						</span>
					</div>
				{/each}
				{#if hits.length > 50}
					<div class="more-note">...and {hits.length - 50} more</div>
				{/if}
			</div>
		{/if}
	{/if}
</div>

<style>
	.watchlist-card {
		background: var(--bg-card);
		border: 1px solid var(--border);
		border-radius: var(--radius);
		overflow: hidden;
	}

	.header {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		width: 100%;
		padding: 0.6rem 1rem;
		background: none;
		border: none;
		border-bottom: 1px solid var(--border);
		cursor: pointer;
		color: var(--text-primary);
	}

	.header:hover { background: var(--bg-hover); }

	.toggle {
		font-size: 0.65rem;
		color: var(--text-muted);
		width: 0.7rem;
		font-family: var(--font-mono);
	}

	.title {
		font-weight: 600;
		font-size: 0.82rem;
	}

	.hit-count {
		font-size: 0.68rem;
		font-family: var(--font-mono);
		color: var(--warning);
		margin-left: auto;
		font-weight: 600;
	}

	.kw-count {
		font-size: 0.68rem;
		font-family: var(--font-mono);
		color: var(--text-muted);
	}

	.input-row {
		display: flex;
		gap: 0.4rem;
		padding: 0.6rem 0.75rem;
		border-bottom: 1px solid var(--border-subtle);
	}

	.input-row input {
		flex: 1;
		background: var(--bg-secondary);
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		padding: 0.4rem 0.6rem;
		color: var(--text-primary);
		font-size: 0.8rem;
		outline: none;
	}

	.input-row input:focus { border-color: var(--accent); }
	.input-row input::placeholder { color: var(--text-muted); }

	.btn-add {
		background: var(--accent);
		color: #fff;
		border: none;
		border-radius: var(--radius-sm);
		width: 28px;
		height: 28px;
		font-size: 1rem;
		font-weight: 600;
		cursor: pointer;
		display: flex;
		align-items: center;
		justify-content: center;
	}

	.btn-add:hover { background: var(--accent-dim); }
	.btn-add:disabled { opacity: 0.4; cursor: default; }

	.keyword-list {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		padding: 0.5rem 0.75rem;
	}

	.keyword-tag {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		padding: 0.2rem 0.5rem;
		background: var(--accent-muted);
		border: 1px solid var(--accent);
		border-radius: var(--radius-sm);
		font-size: 0.72rem;
		font-family: var(--font-mono);
		color: var(--accent);
		font-weight: 500;
	}

	.tag-remove {
		background: none;
		border: none;
		color: var(--text-muted);
		font-size: 0.7rem;
		cursor: pointer;
		padding: 0;
		line-height: 1;
	}

	.tag-remove:hover { color: var(--danger); }

	.empty-hint {
		padding: 0.75rem;
		font-size: 0.72rem;
		color: var(--text-muted);
		line-height: 1.5;
	}

	.hits-area {
		border-top: 1px solid var(--border);
		max-height: 320px;
		overflow-y: auto;
	}

	.hits-header {
		padding: 0.4rem 0.75rem;
		font-size: 0.7rem;
		font-weight: 600;
		color: var(--warning);
		background: var(--bg-secondary);
		border-bottom: 1px solid var(--border-subtle);
		text-transform: uppercase;
		letter-spacing: 0.06em;
	}

	.hit-row {
		display: flex;
		flex-direction: column;
		gap: 0.15rem;
		padding: 0.4rem 0.75rem;
		border-bottom: 1px solid var(--border-subtle);
		font-size: 0.75rem;
	}

	.hit-row:hover { background: var(--bg-hover); }

	.hit-meta {
		display: flex;
		gap: 0.5rem;
		align-items: baseline;
	}

	.hit-sender {
		font-weight: 600;
		font-size: 0.72rem;
		color: var(--accent);
	}

	.hit-time {
		font-size: 0.65rem;
		font-family: var(--font-mono);
		color: var(--text-muted);
	}

	.hit-body {
		color: var(--text-primary);
		font-size: 0.75rem;
		line-height: 1.4;
	}

	.hit-body mark {
		background: var(--warning);
		color: #000;
		padding: 0 2px;
		border-radius: 1px;
		font-weight: 600;
	}

	.hit-tags {
		display: flex;
		gap: 0.25rem;
		margin-top: 0.1rem;
	}

	.match-tag {
		font-size: 0.6rem;
		padding: 0.1rem 0.35rem;
		background: var(--warning);
		color: #000;
		border-radius: var(--radius-sm);
		font-family: var(--font-mono);
		font-weight: 600;
	}

	.more-note {
		padding: 0.5rem 0.75rem;
		font-size: 0.68rem;
		color: var(--text-muted);
		text-align: center;
	}
</style>
