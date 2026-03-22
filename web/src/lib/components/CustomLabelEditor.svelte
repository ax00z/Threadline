<script lang="ts">
	import { getNerLabels, setNerLabels } from '$lib/api';
	import { onMount } from 'svelte';

	let customLabels = $state<string[]>([]);
	let input = $state('');
	let expanded = $state(false);
	let saving = $state(false);

	onMount(async () => {
		try {
			const data = await getNerLabels();
			customLabels = data.custom;
		} catch {
			// ignore on load failure
		}
	});

	async function addLabel() {
		const label = input.trim().toLowerCase();
		if (!label || customLabels.includes(label)) return;
		saving = true;
		try {
			const updated = [...customLabels, label];
			const result = await setNerLabels(updated);
			customLabels = result.custom;
			input = '';
		} catch {
			// silent
		}
		saving = false;
	}

	async function removeLabel(label: string) {
		saving = true;
		try {
			const updated = customLabels.filter((l) => l !== label);
			const result = await setNerLabels(updated);
			customLabels = result.custom;
		} catch {
			// silent
		}
		saving = false;
	}

	function handleKeydown(e: KeyboardEvent) {
		if (e.key === 'Enter') {
			e.preventDefault();
			addLabel();
		}
	}
</script>

<div class="label-editor">
	<button class="editor-toggle" onclick={() => (expanded = !expanded)}>
		<span class="toggle-icon">{expanded ? '▾' : '▸'}</span>
		Custom Entity Types
		{#if customLabels.length > 0}
			<span class="count">({customLabels.length})</span>
		{/if}
	</button>

	{#if expanded}
		<div class="editor-body">
			{#if customLabels.length > 0}
				<div class="tag-list">
					{#each customLabels as label}
						<span class="tag">
							{label}
							<button class="tag-x" onclick={() => removeLabel(label)} disabled={saving}>&times;</button>
						</span>
					{/each}
				</div>
			{/if}
			<div class="input-row">
				<input
					type="text"
					placeholder="e.g. code phrase, safe house..."
					bind:value={input}
					onkeydown={handleKeydown}
					disabled={saving}
				/>
				<button class="btn-add" onclick={addLabel} disabled={saving || !input.trim()}>
					Add
				</button>
			</div>
			<p class="hint">
				Custom labels are used by GLiNER for zero-shot detection. Re-upload to apply.
			</p>
		</div>
	{/if}
</div>

<style>
	.label-editor {
		border-bottom: 1px solid var(--border);
	}

	.editor-toggle {
		display: flex;
		align-items: center;
		gap: 0.4rem;
		width: 100%;
		padding: 0.5rem 1rem;
		background: none;
		border: none;
		cursor: pointer;
		font-size: 0.75rem;
		color: var(--text-secondary);
		text-align: left;
		font-family: var(--font-mono);
	}

	.editor-toggle:hover {
		color: var(--text-primary);
		background: var(--bg-hover);
	}

	.toggle-icon {
		font-size: 0.65rem;
		color: var(--text-muted);
		width: 0.8rem;
	}

	.count {
		color: var(--text-muted);
		font-size: 0.7rem;
	}

	.editor-body {
		padding: 0.4rem 1rem 0.6rem;
	}

	.tag-list {
		display: flex;
		flex-wrap: wrap;
		gap: 0.3rem;
		margin-bottom: 0.5rem;
	}

	.tag {
		display: inline-flex;
		align-items: center;
		gap: 0.3rem;
		padding: 0.2rem 0.5rem;
		font-size: 0.72rem;
		background: var(--accent);
		color: #fff;
		border-radius: 9999px;
		font-family: var(--font-mono);
	}

	.tag-x {
		background: none;
		border: none;
		color: rgba(255, 255, 255, 0.7);
		cursor: pointer;
		font-size: 0.85rem;
		padding: 0;
		line-height: 1;
	}

	.tag-x:hover {
		color: #fff;
	}

	.input-row {
		display: flex;
		gap: 0.4rem;
	}

	.input-row input {
		flex: 1;
		padding: 0.35rem 0.6rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--bg-secondary);
		color: var(--text-primary);
		font-size: 0.75rem;
		font-family: var(--font-mono);
	}

	.input-row input:focus {
		outline: none;
		border-color: var(--accent);
	}

	.btn-add {
		padding: 0.35rem 0.7rem;
		border: 1px solid var(--border);
		border-radius: var(--radius-sm);
		background: var(--bg-secondary);
		color: var(--text-secondary);
		font-size: 0.72rem;
		font-family: var(--font-mono);
		cursor: pointer;
		text-transform: uppercase;
		letter-spacing: 0.05em;
	}

	.btn-add:hover:not(:disabled) {
		border-color: var(--accent);
		color: var(--accent);
	}

	.btn-add:disabled {
		opacity: 0.4;
		cursor: default;
	}

	.hint {
		margin-top: 0.4rem;
		font-size: 0.68rem;
		color: var(--text-muted);
	}
</style>
