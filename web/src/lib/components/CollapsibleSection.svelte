<script lang="ts">
	import type { Snippet } from 'svelte';

	let {
		title,
		defaultOpen = true,
		badge = '',
		children
	}: {
		title: string;
		defaultOpen?: boolean;
		badge?: string;
		children: Snippet;
	} = $props();

	let open = $state(defaultOpen);
</script>

<section class="collapsible-section" class:collapsed={!open}>
	<button class="section-header" onclick={() => (open = !open)}>
		<span class="chevron">{open ? '▾' : '▸'}</span>
		<span class="section-title">{title}</span>
		{#if badge}
			<span class="section-badge">{badge}</span>
		{/if}
		<span class="toggle-label">{open ? 'collapse' : 'expand'}</span>
	</button>
	{#if open}
		<div class="section-body">
			{@render children()}
		</div>
	{/if}
</section>

<style>
	.collapsible-section {
		content-visibility: auto;
	}

	.section-header {
		display: flex;
		align-items: center;
		gap: 0.45rem;
		width: 100%;
		padding: 0.5rem 0.75rem;
		border: none;
		border-radius: var(--radius-sm, 6px);
		background: var(--bg-secondary);
		cursor: pointer;
		color: var(--text-primary);
		transition: background 0.15s;
		border: 1px solid var(--border-subtle);
	}

	.section-header:hover {
		background: var(--bg-hover);
	}

	.chevron {
		font-size: 0.65rem;
		color: var(--text-muted);
		width: 0.75rem;
		flex-shrink: 0;
	}

	.section-title {
		font-weight: 600;
		font-size: 0.78rem;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--text-secondary);
	}

	.section-badge {
		font-size: 0.68rem;
		color: var(--text-muted);
		font-family: var(--font-mono);
		margin-left: auto;
	}

	.toggle-label {
		font-size: 0.62rem;
		color: var(--text-muted);
		text-transform: lowercase;
		letter-spacing: 0;
		font-weight: 400;
	}

	.section-body {
		margin-top: 0.5rem;
	}
</style>
