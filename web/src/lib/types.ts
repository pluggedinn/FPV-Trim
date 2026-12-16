// Mirrors analyzer/whoopdvr/events.py. Keep the two in sync.

export type EventKind = "arm" | "disarm" | "race_start" | "gate" | "crash";
export type Source = "hdzero" | "analog" | "unknown";

export interface ClipEvent {
  kind: EventKind;
  t: number; // seconds from the start of the raw .ts
  confidence: number;
  detector: string;
  note: string;
}

export interface Lap {
  index: number;
  start: number;
  end: number;
  duration: number;
  crash: boolean; // a crash happened during the lap
  estimated: boolean; // one end was estimated from other anchors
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
  laps: Lap[];
  junk: boolean;
  junk_reason: string;
  analyzed: string[];
}

export interface MotionCurve {
  step: number; // seconds per value
  values: number[];
}

export type Clip = ClipEvents & { motion: MotionCurve | null };

// data/<day>/passes/passes.json, written by analyzer/whoopdvr/passes.py.
export interface PassManifest {
  anchor: { clip: string; t: number; picked: boolean; file: string | null };
  period: number;
  clips: { clip: string; passes: { t: number; score: number; estimated: boolean; file: string | null }[] }[];
}

// What `whoopdvr gate --json` prints.
export interface GateResult {
  ok: boolean;
  warnings: string[];
  clips?: { clip: string; passes: number; laps: number; best: number | null }[];
}
