<script lang="ts">
	import { onMount } from 'svelte';
	import type { Message } from '$lib/types';
	import { filterState, setTimeRange, clearTimeRange } from '$lib/selection.svelte';
	import { theme } from '$lib/theme.svelte';
	import {
		Chart,
		BarController,
		CategoryScale,
		LinearScale,
		BarElement,
		Tooltip
	} from 'chart.js';

	Chart.register(BarController, CategoryScale, LinearScale, BarElement, Tooltip);

	let { messages }: { messages: Message[] } = $props();

	let canvas: HTMLCanvasElement;
	let chart: Chart | undefined;
	let allLabels: string[] = [];
	let collapsed = $state(false);

	let dragStartIdx: number | null = null;
	let dragEndIdx: number | null = null;
	let isDragging = false;
	let rafPending = false;

	function themeColors() {
		const isLight = theme.value === 'light';
		return {
			base: isLight ? '#5c6e2e40' : '#2d7ff940',
			dim: isLight ? '#5c6e2e12' : '#2d7ff912',
			accent: isLight ? '#5c6e2e' : '#2d7ff9',
			grid: isLight ? '#c4c0b680' : '#1b253580',
			tick: isLight ? '#5a5650' : '#768390',
		};
	}

	function buildDailyCounts() {
		const counts = new Map<string, number>();
		for (const m of messages) {
			const day = m.timestamp.slice(0, 10);
			counts.set(day, (counts.get(day) || 0) + 1);
		}
		const sorted = [...counts.keys()].sort();
		if (sorted.length < 2)
			return { labels: sorted, values: sorted.map((d) => counts.get(d) || 0) };
		const start = new Date(sorted[0]);
		const end = new Date(sorted[sorted.length - 1]);
		const labels: string[] = [];
		const values: number[] = [];
		for (let d = new Date(start); d <= end; d.setDate(d.getDate() + 1)) {
			const key = d.toISOString().slice(0, 10);
			labels.push(key);
			values.push(counts.get(key) || 0);
		}
		return { labels, values };
	}

	function getBarIndex(e: MouseEvent): number | null {
		if (!chart) return null;
		const rect = canvas.getBoundingClientRect();
		const x = e.clientX - rect.left;
		const xScale = chart.scales.x;
		if (!xScale) return null;
		let closest = -1;
		let closestDist = Infinity;
		for (let i = 0; i < allLabels.length; i++) {
			const px = xScale.getPixelForValue(i);
			const dist = Math.abs(px - x);
			if (dist < closestDist) {
				closestDist = dist;
				closest = i;
			}
		}
		return closest >= 0 ? closest : null;
	}

	function handleMouseDown(e: MouseEvent) {
		const idx = getBarIndex(e);
		if (idx === null) return;
		isDragging = true;
		dragStartIdx = idx;
		dragEndIdx = idx;
	}

	function handleMouseMove(e: MouseEvent) {
		if (!isDragging) return;
		const idx = getBarIndex(e);
		if (idx !== null) dragEndIdx = idx;
		// Throttle visual updates via rAF to avoid render thrashing
		if (!rafPending) {
			rafPending = true;
			requestAnimationFrame(() => {
				updateBrushVisuals();
				rafPending = false;
			});
		}
	}

	function handleMouseUp() {
		if (!isDragging) return;
		isDragging = false;
		if (dragStartIdx !== null && dragEndIdx !== null) {
			const lo = Math.min(dragStartIdx, dragEndIdx);
			const hi = Math.max(dragStartIdx, dragEndIdx);
			const startDate = allLabels[lo];
			const endDate = allLabels[hi];
			setTimeRange(startDate + 'T00:00:00', endDate + 'T23:59:59');
		}
		updateBrushVisuals();
	}

	function handleMouseLeave() {
		if (isDragging) handleMouseUp();
	}

	function updateBrushVisuals() {
		if (!chart || !chart.data.datasets[0]) return;
		const colors = themeColors();
		const ds = chart.data.datasets[0];
		if (dragStartIdx !== null && dragEndIdx !== null) {
			const lo = Math.min(dragStartIdx, dragEndIdx);
			const hi = Math.max(dragStartIdx, dragEndIdx);
			ds.backgroundColor = allLabels.map((_, i) =>
				i >= lo && i <= hi ? colors.base : colors.dim
			) as any;
			ds.borderColor = allLabels.map((_, i) =>
				i >= lo && i <= hi ? colors.accent : colors.accent + '30'
			) as any;
		}
		chart.update('none');
	}

	function handleClearRange() {
		clearTimeRange();
		dragStartIdx = null;
		dragEndIdx = null;
		if (chart && chart.data.datasets[0]) {
			const colors = themeColors();
			chart.data.datasets[0].backgroundColor = colors.base;
			chart.data.datasets[0].borderColor = colors.accent;
			chart.update('none');
		}
	}

	// Sync brush reset when external code clears time range
	$effect(() => {
		if (!filterState.timeRange && chart && chart.data.datasets[0]) {
			dragStartIdx = null;
			dragEndIdx = null;
			const colors = themeColors();
			chart.data.datasets[0].backgroundColor = colors.base;
			chart.data.datasets[0].borderColor = colors.accent;
			chart.update('none');
		}
	});

	// Update chart colors when theme changes
	$effect(() => {
		if (!chart) return;
		const _t = theme.value; // track dependency
		const colors = themeColors();
		const xScale = chart.options.scales?.x as any;
		const yScale = chart.options.scales?.y as any;
		if (xScale) { xScale.grid.color = colors.grid; xScale.ticks.color = colors.tick; }
		if (yScale) { yScale.grid.color = colors.grid; yScale.ticks.color = colors.tick; }
		// Reset bar colors if no brush active
		if (dragStartIdx === null && chart.data.datasets[0]) {
			chart.data.datasets[0].backgroundColor = colors.base;
			chart.data.datasets[0].borderColor = colors.accent;
		}
		chart.update('none');
	});

	onMount(() => {
		const dc = buildDailyCounts();
		allLabels = dc.labels;
		if (dc.labels.length === 0) return;

		const colors = themeColors();

		requestAnimationFrame(() => {
			if (collapsed || !canvas) return;
			chart = new Chart(canvas, {
				type: 'bar',
				data: {
					labels: dc.labels,
					datasets: [
						{
							data: dc.values,
							backgroundColor: colors.base,
							borderColor: colors.accent,
							borderWidth: 1,
							borderRadius: 2
						}
					]
				},
				options: {
					responsive: true,
					maintainAspectRatio: false,
					animation: false,
					plugins: {
						legend: { display: false },
						tooltip: {
							callbacks: {
								title: (items: any[]) => {
									const d = new Date(items[0].label);
									return d.toLocaleDateString('en-US', {
										weekday: 'short',
										month: 'short',
										day: 'numeric',
										year: 'numeric'
									});
								},
								label: (ctx: any) => `${ctx.raw.toLocaleString()} messages`
							}
						}
					},
					scales: {
						x: {
							grid: { color: colors.grid },
							ticks: {
								color: colors.tick,
								maxRotation: 0,
								maxTicksLimit: 12,
								callback: function (_: any, index: number) {
									const label = dc.labels[index];
									if (!label) return '';
									const d = new Date(label);
									return d.toLocaleDateString('en-US', {
										month: 'short',
										day: 'numeric'
									});
								}
							}
						},
						y: {
							beginAtZero: true,
							grid: { color: colors.grid },
							ticks: { color: colors.tick }
						}
					}
				}
			});

			canvas.addEventListener('mousedown', handleMouseDown);
			canvas.addEventListener('mousemove', handleMouseMove);
			canvas.addEventListener('mouseup', handleMouseUp);
			canvas.addEventListener('mouseleave', handleMouseLeave);
		});

		return () => {
			canvas?.removeEventListener('mousedown', handleMouseDown);
			canvas?.removeEventListener('mousemove', handleMouseMove);
			canvas?.removeEventListener('mouseup', handleMouseUp);
			canvas?.removeEventListener('mouseleave', handleMouseLeave);
			chart?.destroy();
		};
	});
</script>

<div class="timeline">
	<button class="section-toggle" onclick={() => collapsed = !collapsed}>
		<span class="toggle-icon">{collapsed ? '▸' : '▾'}</span>
		<span class="toggle-title">Activity Over Time</span>
		{#if filterState.timeRange}
			<span class="clear-range" role="button" tabindex="0" onclick={(e) => { e.stopPropagation(); handleClearRange(); }} onkeydown={(e) => { if (e.key === 'Enter') { e.stopPropagation(); handleClearRange(); } }}>Clear range</span>
		{/if}
		<span class="hint">drag to select a time range</span>
	</button>
	{#if !collapsed}
		<div class="chart-area">
			<canvas bind:this={canvas}></canvas>
		</div>
	{/if}
</div>

<style>
	.timeline {
		background: var(--bg-card);
		border-radius: var(--radius);
	}

	.section-toggle {
		display: flex;
		align-items: center;
		gap: 0.5rem;
		width: 100%;
		padding: 0.75rem 1rem;
		background: none;
		border: none;
		cursor: pointer;
		color: var(--text-primary);
	}

	.section-toggle:hover { background: var(--bg-hover); }

	.toggle-icon {
		font-size: 0.7rem;
		color: var(--text-muted);
		width: 0.8rem;
	}

	.toggle-title {
		font-size: 0.8rem;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--text-secondary);
		font-weight: 600;
	}

	.hint {
		font-size: 0.68rem;
		color: var(--text-muted);
		margin-left: auto;
	}

	.clear-range {
		background: none;
		border: 1px solid var(--accent);
		border-radius: var(--radius-sm);
		color: var(--accent);
		font-size: 0.68rem;
		padding: 0.15rem 0.4rem;
		cursor: pointer;
		font-family: inherit;
	}

	.clear-range:hover {
		background: var(--accent);
		color: #fff;
	}

	.chart-area {
		height: 200px;
		position: relative;
		cursor: crosshair;
		padding: 0.5rem 1rem 1rem;
	}
</style>
