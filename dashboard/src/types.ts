export interface Job {
  id: string;
  workflow: string;
  prompt: string;
  seed: number;
  asset_id: string;
  status: string;
  created: string;
  note: string;
  edits: unknown[];
  image_sha256: string | null;
  width: number | null;
  height: number | null;
  has_image: boolean;
  comfy: { url: string; reachable: boolean; detail: string; batch_command: string } | null;
  decision_at: string | null;
  owner_rating: number | null;
}

export interface SetImage {
  name: string;
  bucket: string;
  caption: string;
  tags: string[];
  width: number | null;
  height: number | null;
  sha256: string;
  owner_rating: number | null;
}

export interface ArtSet {
  id: string;
  name: string;
  created: string;
  counts?: { inbox: number; kept: number; rejected: number };
  images?: SetImage[];
}

export interface Draft {
  id: string;
  title: string;
  workflow: string;
  asset_id: string;
  prompt: string;
  seed: number;
  status: string;
  created: string;
  job_id: string;
}

export interface LedgerRow {
  key: string;
  license: string;
  size: number | null;
  sha256: string;
  present: boolean;
  size_matches: boolean;
}
