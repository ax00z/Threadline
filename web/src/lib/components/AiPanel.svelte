<script lang="ts">
	import { summarize, getSenderBriefing, askQuestion } from '$lib/api';

	let {
		llmAvailable = false,
		semanticAvailable = false,
		senders = [] as string[],
	}: {
		llmAvailable?: boolean;
		semanticAvailable?: boolean;
		senders?: string[];
	} = $props();

	type Tab = 'summarize' | 'briefing' | 'ask';
	let activeTab = $state<Tab>('summarize');
	let collapsed = $state(false);

	// Summarize state
	let summaryText = $state('');
	let summarySender = $state('');
	let summaryLoading = $state(false);

	// Briefing state
	let briefingText = $state('');
	let briefingSender = $state('');
	let briefingLoading = $state(false);

	// Ask state
	let askInput = $state('');
	let useSemantic = $state(true);
	let askLoading = $state(false);
	let conversation = $state<{ q: string; a: string }[]>([]);

	async function handleSummarize() {
		summaryLoading = true;
		try {
			const data = await summarize(summarySender || undefined);
			summaryText = data.summary;
		} catch (e: unknown) {
			summaryText = `Error: ${e instanceof Error ? e.message : 'Failed'}`;
		}
		summaryLoading = false;
	}

	async function handleBriefing() {
		if (!briefingSender) return;
		briefingLoading = true;
		try {
			const data = await getSenderBriefing(briefingSender);
			briefingText = data.briefing;
		} catch (e: unknown) {
			briefingText = `Error: ${e instanceof Error ? e.message : 'Failed'}`;
		}
		briefingLoading = false;
	}

	async function handleAsk() {
		const q = askInput.trim();
		if (!q) return;
		askLoading = true;
		askInput = '';
		try {
			const data = await askQuestion(q, useSemantic && semanticAvailable);
			conversation = [...conversation, { q, a: data.answer }];
		} catch (e: unknown) {
			conversation = [...conversation, { q, a: `Error: ${e instanceof Error ? e.message : 'Failed'}` }];
		}
		askLoading = false;
	}

	function handleAskKeydown(e: KeyboardEvent) {
		if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
			e.preventDefault();
			handleAsk();
		}
	}
</script>

<div class="panel">
	<button class="panel-header" onclick={() => (collapsed = !collapsed)}>
		<span class="toggle-icon">{collapsed ? '▸' : '▾'}</span>
		<span class="title">AI Analysis</span>
		<span class="meta">{llmAvailable ? 'ready' : 'model not loaded'}</span>
	</button>

	{#if !collapsed}
		{#if !llmAvailable}
			<div class="unavailable">
				<p>Local LLM not available.</p>
				<p class="hint">
					Download a GGUF model and place it at<br />
					<code>~/.cache/threadline/qwen3-4b-q4_k_m.gguf</code><br />
					or set <code>THREADLINE_LLM_MODEL</code> env var.
				</p>
			</div>
		{:else}
			<div class="tabs">
				<button class="tab" class:active={activeTab === 'summarize'} onclick={() => (activeTab = 'summarize')}>Summarize</button>
				<button class="tab" class:active={activeTab === 'briefing'} onclick={() => (activeTab = 'briefing')}>Briefing</button>
				<button class="tab" class:active={activeTab === 'ask'} onclick={() => (activeTab = 'ask')}>Ask</button>
			</div>

			<div class="tab-content">
				{#if activeTab === 'summarize'}
					<div class="control-row">
						<select bind:value={summarySender}>
							<option value="">All senders</option>
							{#each senders as s}
								<option value={s}>{s}</option>
							{/each}
						</select>
						<button class="btn-action" onclick={handleSummarize} disabled={summaryLoading}>
							{summaryLoading ? 'Generating...' : 'Summarize'}
						</button>
					</div>
					{#if summaryText}
						<div class="output">{summaryText}</div>
					{/if}

				{:else if activeTab === 'briefing'}
					<div class="control-row">
						<select bind:value={briefingSender}>
							<option value="">Select sender</option>
							{#each senders as s}
								<option value={s}>{s}</option>
							{/each}
						</select>
						<button class="btn-action" onclick={handleBriefing} disabled={briefingLoading || !briefingSender}>
							{briefingLoading ? 'Generating...' : 'Generate Briefing'}
						</button>
					</div>
					{#if briefingText}
						<div class="output">{briefingText}</div>
					{/if}

				{:else if activeTab === 'ask'}
					<div class="conversation">
						{#each conversation as turn}
							<div class="turn-q"><strong>Q:</strong> {turn.q}</div>
							<div class="turn-a">{turn.a}</div>
						{/each}
					</div>
					<div class="ask-row">
						<input
							type="text"
							placeholder="Ask about the communications... (Ctrl+Enter)"
							bind:value={askInput}
							onkeydown={handleAskKeydown}
							disabled={askLoading}
						/>
						<button class="btn-action" onclick={handleAsk} disabled={askLoading || !askInput.trim()}>
							{askLoading ? '...' : 'Ask'}
						</button>
					</div>
					{#if semanticAvailable}
						<label class="semantic-toggle">
							<input type="checkbox" bind:checked={useSemantic} />
							<span>Use semantic search for context (RAG)</span>
						</label>
					{/if}
				{/if}
			</div>
		{/if}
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

	.unavailable {
		padding: 1.5rem;
		text-align: center;
		color: var(--text-muted);
		font-size: 0.82rem;
	}

	.unavailable .hint {
		margin-top: 0.6rem;
		font-size: 0.72rem;
		line-height: 1.6;
	}

	.unavailable code {
		background: var(--bg-secondary);
		padding: 0.1rem 0.4rem;
		border-radius: 3px;
		font-family: var(--font-mono);
		font-size: 0.7rem;
	}

	.tabs {
		display: flex;
		border-bottom: 1px solid var(--border);
	}

	.tab {
		flex: 1;
		padding: 0.5rem;
		background: none;
		border: none;
		border-bottom: 2px solid transparent;
		color: var(--text-secondary);
		font-size: 0.75rem;
		font-family: var(--font-mono);
		cursor: pointer;
		text-transform: uppercase;
		letter-spacing: 0.05em;
		transition: all 0.15s;
	}

	.tab:hover {
		color: var(--text-primary);
		background: var(--bg-hover);
	}

	.tab.active {
		color: var(--accent);
		border-bottom-color: var(--accent);
	}

	.tab-content {
		padding: 0.75rem 1rem;
	}

	.control-row {
		display: flex;
		gap: 0.4rem;
		margin-bottom: 0.5rem;
	}

	.control-row select {
		flex: 1;
		padding: 0.4rem 0.6rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--bg-secondary);
		color: var(--text-primary);
		font-size: 0.78rem;
		font-family: var(--font-mono);
	}

	.btn-action {
		padding: 0.4rem 0.8rem;
		border: 1px solid var(--accent);
		border-radius: var(--radius-sm);
		background: var(--accent);
		color: #fff;
		font-size: 0.72rem;
		font-family: var(--font-mono);
		cursor: pointer;
		text-transform: uppercase;
		letter-spacing: 0.05em;
		white-space: nowrap;
	}

	.btn-action:hover:not(:disabled) {
		opacity: 0.9;
	}

	.btn-action:disabled {
		opacity: 0.4;
		cursor: default;
	}

	.output {
		padding: 0.75rem;
		background: var(--bg-secondary);
		border-radius: var(--radius-sm);
		font-size: 0.8rem;
		color: var(--text-primary);
		line-height: 1.6;
		white-space: pre-wrap;
		max-height: 300px;
		overflow-y: auto;
	}

	.conversation {
		max-height: 250px;
		overflow-y: auto;
		margin-bottom: 0.5rem;
	}

	.turn-q {
		font-size: 0.78rem;
		color: var(--accent);
		margin-top: 0.5rem;
		padding: 0.3rem 0;
	}

	.turn-a {
		font-size: 0.8rem;
		color: var(--text-primary);
		line-height: 1.5;
		padding: 0.4rem 0.6rem;
		background: var(--bg-secondary);
		border-radius: var(--radius-sm);
		margin-bottom: 0.3rem;
		white-space: pre-wrap;
	}

	.ask-row {
		display: flex;
		gap: 0.4rem;
	}

	.ask-row input {
		flex: 1;
		padding: 0.5rem 0.75rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--bg-secondary);
		color: var(--text-primary);
		font-size: 0.8rem;
		font-family: var(--font-mono);
	}

	.ask-row input:focus {
		outline: none;
		border-color: var(--accent);
	}

	.semantic-toggle {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		margin-top: 0.4rem;
		font-size: 0.72rem;
		color: var(--text-muted);
		cursor: pointer;
	}

	.semantic-toggle input {
		accent-color: var(--accent);
	}
</style>
