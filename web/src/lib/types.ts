export interface Message {
	timestamp: string;
	sender: string;
	body: string;
	line_number: number;
	source_format: string;
	entities: Record<string, unknown>[];
	chain_hash?: string;
	previous_hash?: string;
	chain_index?: number;
}

export interface ChainResult {
	valid: boolean;
	checked: number;
	broken_at: number | null;
}

export type DateOrder = 'auto' | 'dmy' | 'mdy';

export interface SourceFile {
	filename: string;
	sha256: string;
	size_bytes: number;
	received_at: string;
}

export interface ParseReport {
	source_format: string;
	messages: number;
	date_order: '' | 'dmy' | 'mdy';
	date_order_basis: '' | 'set' | 'detected' | 'arabic' | 'assumed' | 'conflict';
	undated: number;
	excluded: { line_number: number; reason: string; text: string }[];
	warnings: string[];
}

export interface SenderBreakdown {
	[sender: string]: number;
}

export interface ParseStats {
	total_messages: number;
	unique_senders: number;
	senders: SenderBreakdown;
	first_message: string;
	last_message: string;
	source_format: string;
}

export interface GraphNode {
	id: string;
	message_count: number;
	degree_centrality: number;
	betweenness_centrality: number;
	closeness_centrality: number;
	pagerank: number;
	community: number;
}

export interface GraphEdge {
	source: string;
	target: string;
	weight: number;
}

export interface Community {
	id: number;
	members: string[];
	size: number;
	total_messages: number;
}

export interface GraphData {
	nodes: GraphNode[];
	edges: GraphEdge[];
	communities: Community[];
}

export interface NerEntity {
	text: string;
	label: string;
	count: number;
	senders: string[];
}

export interface NerResult {
	entities: Record<string, unknown>[];
	unique_entities: NerEntity[];
	label_counts: Record<string, number>;
	sender_entities: Record<string, Record<string, string[]>>;
	total_found: number;
}

export interface Anomaly {
	kind: 'burst' | 'off_hours' | 'new_contact' | 'keyword_cluster';
	severity: 'high' | 'medium' | 'low';
	timestamp: string;
	description: string;
	message_indices: number[];
	actors: string[];
}

export interface PairwiseStats {
	pair: [string, string];
	first_contact: string;
	last_contact: string;
	message_count: number;
	duration_days: number;
	daily_counts: Record<string, number>;
}

export interface SentimentResult {
	available: boolean;
	overall: { positive: number; negative: number; neutral: number; compound: number };
	per_sender: Record<string, { positive: number; negative: number; neutral: number; compound: number; message_count: number }>;
	timeline: { timestamp: string; compound: number; sender: string }[];
	extremes: {
		most_positive: { body: string; sender: string; timestamp: string; compound: number } | null;
		most_negative: { body: string; sender: string; timestamp: string; compound: number } | null;
	};
	shifts: { timestamp: string; sender: string; description: string; magnitude: number }[];
}

export interface HeatmapData {
	matrix: number[][];
	per_sender: Record<string, number[][]>;
	peak: { day: string; hour: number; count: number };
	day_labels: string[];
}

export interface ResponseTimeData {
	per_sender: Record<string, { avg_seconds: number; median_seconds: number; min_seconds: number; count: number }>;
	pairs: { pair: [string, string]; avg_seconds: number; count: number }[];
	fastest: string | null;
	slowest: string | null;
}

export interface IntelKeyword {
	keyword: string;
	score: number;
	count: number;
	senders: string[];
}

export interface IntelTopic {
	id: number;
	size: number;
	top_terms: string[];
	top_senders: string[];
	sample: string;
}

export interface IntelThreatSender {
	sender: string;
	raw_score: number;
	flagged_messages: number;
	threat_density: number;
}

export interface IntelFlagged {
	index: number;
	sender: string;
	timestamp: string;
	score: number;
	categories: string[];
	body: string;
}

export interface IntelResult {
	keywords: IntelKeyword[];
	topics: { available: boolean; topics: IntelTopic[] };
	threats: {
		level: 'none' | 'low' | 'medium' | 'high';
		flagged_count: number;
		total_messages: number;
		categories: Record<string, number>;
		per_sender: IntelThreatSender[];
		flagged: IntelFlagged[];
	};
}

export interface WatchlistHit {
	index: number;
	sender: string;
	timestamp: string;
	body: string;
	matched_keywords: string[];
}

export interface UploadResponse {
	messages: Message[];
	stats: ParseStats;
	graph: GraphData;
	ner: NerResult;
	chain: ChainResult;
	/** Absent in sessions saved before these were added */
	source?: SourceFile;
	parse_report?: ParseReport;
	anomalies: Anomaly[];
	pairwise: PairwiseStats[];
	sentiment: SentimentResult;
	heatmap: HeatmapData;
	response_times: ResponseTimeData;
	intel: IntelResult;
	watchlist_hits: WatchlistHit[];
}

export type SelectionMode =
	| { kind: 'none' }
	| { kind: 'person'; sender: string }
	| { kind: 'edge'; source: string; target: string }
	| { kind: 'entity'; text: string; label: string; senders: string[] }
	| { kind: 'anomaly'; indices: number[] };
