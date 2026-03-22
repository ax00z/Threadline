<script lang="ts">
	import type { SemanticResult } from '$lib/types';
	import { semanticSearch, findSimilar } from '$lib/api';

	let {
		senderColors = new Map<string, string>(),
	}: {
		senderColors?: Map<string, string>;
	} = $props();

	let query = $state('');
	let results = $state<SemanticResult[]>([]);
	let loading = $state(false);
	let error = $state('');
	let lastQuery = $state('');
	let collapsed = $state(false);
	let similarSource = $state<number | null>(null);

	async function handleSearch() {
		const q = query.trim();
		if (!q) return;
		loading = true;
		error = '';
		similarSource = null;
		try {
			const data = await semanticSearch(q);
			results = data.results;
			lastQuery = q;
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Search failed';
			results = [];
		}
		loading = false;
	}

	async function handleSimilar(rowId: number) {
		loading = true;
		error = '';
		similarSource = rowId;
		try {
			const data = await findSimilar(rowId);
			results = data.results;
			lastQuery = '';
		} catch (e: unknown) {
			error = e instanceof Error ? e.message : 'Search failed';
			results = [];
		}
		loading = false;
	}

	function handleKeydown(e: KeyboardEvent) {
		if (e.key === 'Enter') {
			e.preventDefault();
			handleSearch();
		}
	}

	function senderColor(sender: string): string {
		return senderColors.get(sender) ?? 'var(--text-secondary)';
	}

	function scoreBar(score: number): string {
		return `${Math.round(score * 100)}%`;
	}
</script>

<div class="panel">
	<button class="panel-header" onclick={() => (collapsed = !collapsed)}>
		<span class="toggle-icon">{collapsed ? '▸' : '▾'}</span>
		<span class="title">Semantic Search</span>
		<span class="meta">AI-powered</span>
	</button>

	{#if !collapsed}
		<div class="search-area">
			<div class="input-row">
				<input
					type="text"
					placeholder="Search by meaning... e.g. &quot;messages about meeting locations&quot;"
					bind:value={query}
					onkeydown={handleKeydown}
					disabled={loading}
				/>
				<button class="btn-search" onclick={handleSearch} disabled={loading || !query.trim()}>
					{loading ? '...' : 'Search'}
				</button>
			</div>

			{#if error}
				<div class="error">{error}</div>
			{/if}

			{#if results.length > 0}
				<div class="results-header">
					{#if lastQuery}
						<span class="results-label">Results for "{lastQuery}"</span>
					{:else if similarSource !== null}
						<span class="results-label">Similar to message #{similarSource}</span>
					{/if}
					<span class="results-count">{results.length} matches</span>
				</div>

				<div class="results-list">
					{#each results as r (r.row_id)}
						<div class="result-row">
							<div class="result-top">
								<span class="result-sender" style="color: {senderColor(r.sender)}">{r.sender}</span>
								<span class="result-ts">{new Date(r.timestamp).toLocaleString()}</span>
								<span class="result-score" title="Similarity: {r.score}">
									<span class="score-fill" style="width: {scoreBar(r.score)}"></span>
									<span class="score-text">{(r.score * 100).toFixed(0)}%</span>
								</span>
							</div>
							<div class="result-body">{r.body}</div>
							<button
								class="btn-similar"
								onclick={() => handleSimilar(r.row_id)}
								disabled={loading}
								title="Find messages similar to this one"
							>
								Find similar
							</button>
						</div>
					{/each}
				</div>
			{:else if lastQuery && !loading}
				<div class="no-results">No matches found.</div>
			{/if}
		</div>
	{/if}
</div>

<style>
	.panel {
		background: var(--bg-card);
		border-radius: var(--radius);
		overflow: hidden;
	}

	.panel-header {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.75rem 1rem;
		border-bottom: 1px solid var(--border);
		background: none;
		border-top: none;
		border-left: none;
		border-right: none;
		cursor: pointer;
		width: 100%;
		text-align: left;
		color: inherit;
	}

	.panel-header:hover {
		background: var(--bg-hover);
	}

	.toggle-icon {
		font-size: 0.7rem;
		color: var(--text-muted);
		width: 0.8rem;
	}

	.title {
		font-weight: 600;
		font-size: 0.88rem;
		color: var(--text-primary);
		flex: 1;
	}

	.meta {
		font-size: 0.7rem;
		color: var(--accent);
		font-family: var(--font-mono);
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}

	.search-area {
		padding: 0.75rem 1rem;
	}

	.input-row {
		display: flex;
		gap: 0.4rem;
	}

	.input-row input {
		flex: 1;
		padding: 0.5rem 0.75rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--bg-secondary);
		color: var(--text-primary);
		font-size: 0.8rem;
		font-family: var(--font-mono);
	}

	.input-row input:focus {
		outline: none;
		border-color: var(--accent);
	}

	.btn-search {
		padding: 0.5rem 1rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--accent);
		color: #fff;
		font-size: 0.75rem;
		font-family: var(--font-mono);
		cursor: pointer;
		text-transform: uppercase;
		letter-spacing: 0.05em;
		white-space: nowrap;
	}

	.btn-search:hover:not(:disabled) {
		opacity: 0.9;
	}

	.btn-search:disabled {
		opacity: 0.4;
		cursor: default;
	}

	.error {
		margin-top: 0.5rem;
		padding: 0.4rem 0.6rem;
		background: var(--danger);
		color: #fff;
		font-size: 0.75rem;
		border-radius: var(--radius-sm);
	}

	.results-header {
		display: flex;
		justify-content: space-between;
		align-items: center;
		margin-top: 0.75rem;
		padding-bottom: 0.4rem;
		border-bottom: 1px solid var(--border);
	}

	.results-label {
		font-size: 0.75rem;
		color: var(--text-secondary);
		font-style: italic;
	}

	.results-count {
		font-size: 0.72rem;
		color: var(--text-muted);
		font-family: var(--font-mono);
	}

	.results-list {
		max-height: 400px;
		overflow-y: auto;
	}

	.result-row {
		padding: 0.6rem 0;
		border-bottom: 1px solid var(--border);
	}

	.result-row:last-child {
		border-bottom: none;
	}

	.result-top {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		margin-bottom: 0.25rem;
	}

	.result-sender {
		font-weight: 600;
		font-size: 0.78rem;
	}

	.result-ts {
		font-size: 0.7rem;
		color: var(--text-muted);
		font-family: var(--font-mono);
		flex: 1;
	}

	.result-score {
		position: relative;
		width: 48px;
		height: 14px;
		background: var(--bg-secondary);
		border-radius: 3px;
		overflow: hidden;
		flex-shrink: 0;
	}

	.score-fill {
		position: absolute;
		top: 0;
		left: 0;
		height: 100%;
		background: var(--accent);
		opacity: 0.4;
		border-radius: 3px;
	}

	.score-text {
		position: relative;
		z-index: 1;
		display: flex;
		align-items: center;
		justify-content: center;
		height: 100%;
		font-size: 0.6rem;
		font-family: var(--font-mono);
		color: var(--text-secondary);
	}

	.result-body {
		font-size: 0.78rem;
		color: var(--text-primary);
		line-height: 1.4;
		overflow: hidden;
		display: -webkit-box;
		-webkit-line-clamp: 3;
		-webkit-box-orient: vertical;
	}

	.btn-similar {
		margin-top: 0.3rem;
		padding: 0.15rem 0.5rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: none;
		color: var(--text-muted);
		font-size: 0.68rem;
		font-family: var(--font-mono);
		cursor: pointer;
		text-transform: uppercase;
		letter-spacing: 0.03em;
	}

	.btn-similar:hover:not(:disabled) {
		border-color: var(--accent);
		color: var(--accent);
	}

	.btn-similar:disabled {
		opacity: 0.4;
	}

	.no-results {
		padding: 1rem;
		text-align: center;
		color: var(--text-muted);
		font-size: 0.8rem;
	}
</style>
