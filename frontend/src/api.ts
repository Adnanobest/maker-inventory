const API_BASE = "/api/v1";

export type LocationRecord = {
  id: number;
  cabinet: string;
  drawer: string;
  compartment: string | null;
};

export type LocationCreatePayload = {
  cabinet: string;
  drawer: string;
  compartment?: string | null;
};

export type ComponentRecord = {
  id: number;
  name: string;
  category: string;
  package_type: string;
  quantity: number;
  min_threshold: number;
  unit_price: number;
  location_id: number | null;
  location: LocationRecord | null;
  is_low_stock: boolean;
  supplier_links: Record<string, string>;
};

export type ComponentCreatePayload = {
  name: string;
  category: string;
  package_type: string;
  quantity: number;
  min_threshold: number;
  unit_price: number;
  location_id: number | null;
};

export type ComponentUpdatePayload = {
  name?: string;
  category?: string;
  package_type?: string;
  min_threshold?: number;
  unit_price?: number;
  location_id?: number | null;
};

export type BOMItemRecord = {
  component_id: number;
  quantity_required: number;
  component: ComponentRecord;
  line_cost: number;
  missing_quantity: number;
};

export type ShortageDetail = {
  component_id: number;
  component_name: string;
  required: number;
  available: number;
  missing: number;
};

export type ProjectRecord = {
  id: number;
  name: string;
  description: string | null;
  items: BOMItemRecord[];
  total_build_cost: number;
  can_build: boolean;
  shortages: ShortageDetail[];
};

export type ProjectCreatePayload = {
  name: string;
  description: string | null;
  items: { component_id: number; quantity_required: number }[];
};

export type BuildExecutionResponse = {
  project_id: number;
  project_name: string;
  status: string;
  deducted_components: number;
  message: string;
};

export type ResistorScanResponse = {
  bands: string[];
  value_ohms: number;
  tolerance_pct: number;
  formatted_value: string;
};

function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const detail = (payload as { detail?: unknown }).detail;

  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((entry) => {
        if (entry && typeof entry === "object" && "msg" in entry) {
          return String((entry as { msg: unknown }).msg);
        }
        return "";
      })
      .filter(Boolean);
    if (messages.length > 0) return messages.join("; ");
  }
  if (detail && typeof detail === "object") {
    const obj = detail as {
      message?: string;
      projects?: string[];
      shortages?: ShortageDetail[];
    };
    const parts: string[] = [];
    if (obj.message) parts.push(obj.message);
    if (Array.isArray(obj.projects) && obj.projects.length > 0) {
      parts.push(`Used in: ${obj.projects.join(", ")}`);
    }
    if (Array.isArray(obj.shortages) && obj.shortages.length > 0) {
      const summary = obj.shortages
        .map((s) => `${s.component_name} (short ${s.missing})`)
        .join(", ");
      parts.push(`Shortages: ${summary}`);
    }
    if (parts.length > 0) return parts.join(" — ");
  }
  return fallback;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      // Non-JSON error body (e.g. proxy 502)
    }
    throw new Error(extractErrorMessage(payload, `Request failed (${response.status})`));
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

function jsonHeaders(): HeadersInit {
  return { "Content-Type": "application/json" };
}

export function checkHealth(): Promise<{ status: string; service: string; message: string }> {
  return request("/health");
}

export function listLocations(): Promise<LocationRecord[]> {
  return request(`${API_BASE}/locations/`);
}

export function createLocation(payload: LocationCreatePayload): Promise<LocationRecord> {
  return request(`${API_BASE}/locations/`, {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(payload),
  });
}

export function deleteLocation(locationId: number): Promise<void> {
  return request(`${API_BASE}/locations/${locationId}`, {
    method: "DELETE",
  });
}

export function listComponents(params?: {
  search?: string;
  category?: string;
  location_id?: number;
  low_stock_only?: boolean;
  skip?: number;
  limit?: number;
}): Promise<ComponentRecord[]> {
  const qs = new URLSearchParams();
  if (params?.search) qs.set("search", params.search);
  if (params?.category) qs.set("category", params.category);
  if (params?.location_id !== undefined) qs.set("location_id", String(params.location_id));
  if (params?.low_stock_only) qs.set("low_stock_only", "true");
  if (params?.skip !== undefined) qs.set("skip", String(params.skip));
  qs.set("limit", String(params?.limit ?? 200));

  return request(`${API_BASE}/components/?${qs.toString()}`);
}

export function createComponent(payload: ComponentCreatePayload): Promise<ComponentRecord> {
  return request(`${API_BASE}/components/`, {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(payload),
  });
}

export function updateComponent(
  componentId: number,
  payload: ComponentUpdatePayload,
): Promise<ComponentRecord> {
  return request(`${API_BASE}/components/${componentId}`, {
    method: "PATCH",
    headers: jsonHeaders(),
    body: JSON.stringify(payload),
  });
}

export function adjustComponentStock(
  componentId: number,
  adjustment: number,
): Promise<ComponentRecord> {
  return request(`${API_BASE}/components/${componentId}/adjust-stock`, {
    method: "PATCH",
    headers: jsonHeaders(),
    body: JSON.stringify({ adjustment }),
  });
}

export function deleteComponent(componentId: number): Promise<void> {
  return request(`${API_BASE}/components/${componentId}`, {
    method: "DELETE",
  });
}

export function listProjects(): Promise<ProjectRecord[]> {
  return request(`${API_BASE}/projects/`);
}

export function createProject(payload: ProjectCreatePayload): Promise<ProjectRecord> {
  return request(`${API_BASE}/projects/`, {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(payload),
  });
}

export function buildProject(projectId: number): Promise<BuildExecutionResponse> {
  return request(`${API_BASE}/projects/${projectId}/build`, {
    method: "POST",
  });
}

export function deleteProject(projectId: number): Promise<void> {
  return request(`${API_BASE}/projects/${projectId}`, {
    method: "DELETE",
  });
}

export function scanResistorImage(file: File): Promise<ResistorScanResponse> {
  const formData = new FormData();
  formData.append("image", file);
  return request(`${API_BASE}/recognition/scan-resistor`, {
    method: "POST",
    body: formData,
  });
}