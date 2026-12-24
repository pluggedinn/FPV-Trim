// Mirrors analyzer/whoopdvr/events.py. Keep the two in sync.

export type EventKind = "arm" | "disarm" | "race_start" | "crash";
export type Source = "hdzero" | "analog" | "unknown";

export interface ClipEvent {
  kind: EventKind;
  t: number; // seconds from the start of the raw .ts
  confidence: number;
  detector: string;
  note: string;
}

export interface ClipEvents {
  day: string;
  clip: string;
  raw: string;
  source: Source;
  duration: number;
  width: number;
  height: number;
  fps: number;
  trim_in: number | null;
  trim_out: number | null;
  events: ClipEvent[];
  junk: boolean;
  junk_reason: string;
  osd_read: boolean; // false: no text could be read, trimmed by motion only
  analyzed: string[];
}

export interface MotionCurve {
  step: number; // seconds per value
  values: number[];
}

export type Clip = ClipEvents & { motion: MotionCurve | null };
