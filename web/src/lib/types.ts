// Mirrors analyzer/whoopdvr/events.py. Keep the two in sync.

export type EventKind = "arm" | "disarm" | "race_start" | "gate" | "crash";
export type Source = "hdzero" | "analog" | "unknown";

export interface ClipEvent {
  kind: EventKind;
  t: number; // seconds from start of source.mp4
  confidence: number;
  detector: string;
  note: string;
}

export interface Lap {
  index: number;
  start: number;
  end: number;
  duration: number;
}

export interface ClipEvents {
  day: string;
  clip: string;
  source: Source;
  duration: number;
  width: number;
  height: number;
  fps: number;
  trim_in: number | null;
  trim_out: number | null;
  events: ClipEvent[];
  laps: Lap[];
  signal_quality: number | null;
  analyzed: string[];
}
