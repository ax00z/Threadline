<script lang="ts">
	import type { Message } from '$lib/types';
	import { filterState, selectPerson, clearSelection } from '$lib/selection.svelte';

	let {
		messages,
		senderColors
	}: {
		messages: Message[];
		senderColors: Map<string, string>;
	} = $props();

	// Virtual scrolling constants
	const ROW_HEIGHT = 36;
	const OVERSCAN = 5;

	let search = $state('');
	let debouncedSearch = $state('');
	let searchTimer: ReturnType<typeof setTimeout> | undefined;
	let collapsed = $state(false);
	let scrollEl: HTMLDivElement | undefined = $state();
	let scrollTop = $state(0);
	let clientHeight = $state(600);

	// Debounce search input
	$effect(() => {
		const val = search;
		clearTimeout(searchTimer);
		searchTimer = setTimeout(() => { debouncedSearch = val; }, 200);
	});

	// Pre-index messages by sender for O(1) lookup
	let senderIndex = $derived.by(() => {
		const idx = new Map<string, Message[]>();
		for (const m of messages) {
			let arr = idx.get(m.sender);
			if (!arr) { arr = []; idx.set(m.sender, arr); }
			arr.push(m);
		}
		return idx;
	});

	let filtered = $derived.by(() => {
		const sel = filterState.selection;
		const tr = filterState.timeRange;
		let msgs: Message[];

		if (sel.kind === 'person') {
			msgs = senderIndex.get(sel.sender) || [];
		} else if (sel.kind === 'edge') {
			const a = senderIndex.get(sel.source) || [];
			const b = senderIndex.get(sel.target) || [];
			msgs = a.concat(b);
			msgs.sort((x, y) => x.timestamp < y.timestamp ? -1 : 1);
		} else if (sel.kind === 'entity') {
			const senderSet = new Set(sel.senders);
			const parts: Message[][] = [];
			for (const s of senderSet) {
				const arr = senderIndex.get(s);
				if (arr) parts.push(arr);
			}
			msgs = parts.length === 1 ? parts[0] : parts.flat().sort((x, y) => x.timestamp < y.timestamp ? -1 : 1);
		} else if (sel.kind === 'anomaly') {
			const idxSet = new Set(sel.indices);
			msgs = messages.filter((m) => m.chain_index !== undefined && idxSet.has(m.chain_index));
		} else {
			msgs = messages;
		}

		if (tr) {
			msgs = msgs.filter((m) => m.timestamp >= tr.start && m.timestamp <= tr.end);
		}

		if (debouncedSearch) {
			const q = debouncedSearch.toLowerCase();
			msgs = msgs.filter(
				(m) =>
					m.body.toLowerCase().includes(q) ||
					m.sender.toLowerCase().includes(q)
			);
		}

		return msgs;
	});

	// Reset scroll only when selection or timeRange changes (not on every search keystroke)
	$effect(() => {
		// Track only selection and timeRange — not the search-derived `filtered`
		const _sel = filterState.selection;
		const _tr = filterState.timeRange;
		if (scrollEl) scrollEl.scrollTop = 0;
		scrollTop = 0;
	});

	// Virtual scroll calculations
	let totalHeight = $derived(filtered.length * ROW_HEIGHT);
	let startIdx = $derived(Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - OVERSCAN));
	let endIdx = $derived(Math.min(filtered.length, Math.ceil((scrollTop + clientHeight) / ROW_HEIGHT) + OVERSCAN));
	let visibleSlice = $derived(filtered.slice(startIdx, endIdx));
	let offsetY = $derived(startIdx * ROW_HEIGHT);

	function handleScroll() {
		if (scrollEl) {
			scrollTop = scrollEl.scrollTop;
			clientHeight = scrollEl.clientHeight;
		}
	}

	// label for the active filter
	let filterLabel = $derived.by(() => {
		const sel = filterState.selection;
		if (sel.kind === 'person') return sel.sender;
		if (sel.kind === 'edge') return `${sel.source} ↔ ${sel.target}`;
		if (sel.kind === 'entity') return `${sel.label}: ${sel.text}`;
		if (sel.kind === 'anomaly') return `Flagged (${sel.indices.length} messages)`;
		return '';
	});

	function fmtTime(iso: string): string {
		const d = new Date(iso);
		return (
			d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' }) +
			' ' +
			d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
		);
	}
</script>

<div class="table-wrap" class:collapsed>
	<button class="collapse-header" onclick={() => collapsed = !collapsed}>
		<span class="collapse-icon">{collapsed ? '▸' : '▾'}</span>
		<span class="collapse-title">Messages</span>
		<span class="collapse-count">{filtered.length.toLocaleString()}</span>
	</button>

	{#if !collapsed}
		{#if filterLabel}
			<div class="filter-bar">
				<span class="filter-label">Showing: {filterLabel}</span>
				<button class="filter-clear" onclick={() => clearSelection()}>x</button>
			</div>
		{/if}

		<div class="search-bar">
			<input type="text" bind:value={search} placeholder="Search messages or senders..." />
		</div>

		<div class="scroll-area" bind:this={scrollEl} onscroll={handleScroll}>
			<div class="virtual-container" style="height: {totalHeight}px; position: relative;">
				<div style="transform: translateY({offsetY}px);">
					{#each visibleSlice as msg (msg.line_number)}
						<div class="row" style="height: {ROW_HEIGHT}px; border-left-color: {senderColors.get(msg.sender) || '#555'}">
							<span class="ts">{fmtTime(msg.timestamp)}</span>
							<button
								class="sender"
								style="color: {senderColors.get(msg.sender) || '#aaa'}"
								onclick={() => selectPerson(msg.sender)}
							>
								{msg.sender}
							</button>
							<span class="body">{msg.body}</span>
						</div>
					{/each}
				</div>
			</div>
		</div>

		<div class="scroll-status">
			<span>{filtered.length.toLocaleString()} messages</span>
			{#if filtered.length !== messages.length}
				<span class="filtered-note">(filtered from {messages.length.toLocaleString()})</span>
			{/if}
		</div>
	{/if}
</div>

<style>
	.table-wrap {
		display: flex;
		flex-direction: column;
		height: 600px;
		min-height: 300px;
		max-height: 80vh;
		background: var(--bg-card);
		border-radius: var(--radius);
		overflow: hidden;
	}

	.table-wrap.collapsed {
		height: auto;
		min-height: 0;
		max-height: none;
	}

	.collapse-header {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.6rem 1rem;
		background: none;
		border: none;
		border-bottom: 1px solid var(--border);
		cursor: pointer;
		color: var(--text-primary);
		width: 100%;
		text-align: left;
	}

	.collapse-header:hover {
		background: var(--bg-hover);
	}

	.collapse-icon {
		font-size: 0.7rem;
		color: var(--text-muted);
		width: 0.8rem;
	}

	.collapse-title {
		font-weight: 600;
		font-size: 0.82rem;
	}

	.collapse-count {
		font-size: 0.72rem;
		color: var(--text-muted);
		font-family: var(--font-mono);
		margin-left: auto;
	}

	.filter-bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		padding: 0.4rem 1rem;
		background: var(--accent);
		color: #fff;
		font-size: 0.78rem;
		font-weight: 500;
	}

	.filter-label {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.filter-clear {
		background: none;
		border: none;
		color: #fff;
		font-size: 1rem;
		cursor: pointer;
		padding: 0 0.3rem;
		opacity: 0.7;
		line-height: 1;
	}

	.filter-clear:hover {
		opacity: 1;
	}

	.search-bar {
		display: flex;
		align-items: center;
		gap: 0.75rem;
		padding: 0.75rem 1rem;
		border-bottom: 1px solid var(--border);
		flex-shrink: 0;
	}

	.search-bar input {
		flex: 1;
		background: var(--bg-secondary);
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		padding: 0.5rem 0.75rem;
		color: var(--text-primary);
		font-size: 0.85rem;
		outline: none;
	}

	.search-bar input:focus {
		border-color: var(--accent);
	}

	.search-bar input::placeholder {
		color: var(--text-muted);
	}

	.scroll-area {
		flex: 1;
		overflow-y: auto;
		overflow-x: hidden;
		min-height: 0;
	}

	.virtual-container {
		width: 100%;
	}

	.row {
		display: flex;
		gap: 0.75rem;
		padding: 0 1rem;
		border-left: 3px solid transparent;
		border-bottom: 1px solid var(--border);
		font-size: 0.83rem;
		align-items: center;
		overflow: hidden;
		box-sizing: border-box;
	}

	.row:hover {
		background: var(--bg-hover);
	}

	.ts {
		color: var(--text-muted);
		font-family: var(--font-mono);
		font-size: 0.72rem;
		white-space: nowrap;
		flex-shrink: 0;
	}

	.sender {
		font-weight: 600;
		font-size: 0.78rem;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		flex-shrink: 0;
		width: 110px;
		background: none;
		border: none;
		padding: 0;
		cursor: pointer;
		text-align: left;
	}

	.sender:hover {
		text-decoration: underline;
	}

	.body {
		color: var(--text-primary);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
		flex: 1;
		min-width: 0;
		font-size: 0.78rem;
	}

	.scroll-status {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		padding: 0.35rem 1rem;
		border-top: 1px solid var(--border);
		font-size: 0.68rem;
		font-family: var(--font-mono);
		color: var(--text-muted);
		flex-shrink: 0;
	}

	.filtered-note {
		opacity: 0.6;
	}
</style>
