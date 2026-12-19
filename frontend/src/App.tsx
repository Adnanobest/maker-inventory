import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
  type ReactNode,
} from "react";
import {
  adjustComponentStock,
  buildProject,
  checkHealth,
  createComponent,
  createLocation,
  createProject,
  deleteComponent,
  deleteLocation,
  deleteProject,
  listComponents,
  listLocations,
  listProjects,
  scanResistorImage,
  updateComponent,
  type ComponentRecord,
  type LocationRecord,
  type ProjectRecord,
  type ResistorScanResponse,
} from "./api";

type View = "inventory" | "storage" | "projects" | "scanner";

type BannerState = {
  tone: "error" | "success";
  text: string;
} | null;

type ComponentDraft = {
  name: string;
  category: string;
  package_type: string;
  quantity: number;
  min_threshold: number;
  unit_price: number;
  location_id: number | null;
};

const KNOWN_CATEGORIES = [
  "Resistor",
  "Capacitor",
  "Diode",
  "Inductor",
  "IC",
  "Microcontroller",
  "Transistor",
  "Sensor",
  "Display",
  "Connector",
  "LED",
  "Switch",
];

const PACKAGE_OPTIONS = [
  "Through-Hole",
  "SMD 0805",
  "SMD 1206",
  "SMD Mid-Mount",
  "SMD Module",
  "SMD CD54",
  "SOT-223",
  "DIP-8",
  "DIP-28",
  "DO-35",
  "DO-41",
  "SMA",
  "TO-92",
  "TO-220",
  "Module",
  "Breakout Module",
  "4-Pin Module",
  "2.54mm Pitch",
];

const VENDOR_LABELS: Record<string, string> = {
  digikey: "DigiKey",
  mouser: "Mouser",
  farnell: "Farnell",
  direnc: "Direnc.net",
};

const VALID_BAND_COLORS = new Set([
  "black",
  "brown",
  "red",
  "orange",
  "yellow",
  "green",
  "blue",
  "violet",
  "gray",
  "grey",
  "white",
  "gold",
  "silver",
]);

const icons: Record<string, ReactNode> = {
  inventory: (
    <>
      <path d="M4 7.5h16M6 4h12l1.5 16h-15L6 4Z" />
      <path d="M9 11h6M9 15h4" />
    </>
  ),
  storage: (
    <>
      <rect x="4" y="3" width="16" height="18" rx="2" />
      <path d="M4 9h16M4 15h16M10 6h4M10 12h4M10 18h4" />
    </>
  ),
  projects: (
    <>
      <path d="M4 7h16v13H4zM8 7V4h8v3" />
      <path d="M9 13h6" />
    </>
  ),
  scanner: (
    <>
      <path d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="7" />
      <path d="m20 20-4-4" />
    </>
  ),
  plus: <path d="M12 5v14M5 12h14" />,
  bell: <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4" />,
  arrow: <path d="m9 18 6-6-6-6" />,
  upload: (
    <>
      <path d="M12 16V4m0 0L7 9m5-5 5 5" />
      <path d="M5 14v5h14v-5" />
    </>
  ),
  close: <path d="M6 6l12 12M18 6 6 18" />,
  minus: <path d="M5 12h14" />,
  check: <path d="m5 12 4 4L19 6" />,
  trash: (
    <>
      <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
      <path d="M10 11v6M14 11v6" />
    </>
  ),
};

function Icon({ name, size = 18 }: { name: string; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {icons[name]}
    </svg>
  );
}

function LogoMark() {
  return (
    <div className="logo-mark" aria-hidden="true">
      <span />
      <span />
      <span />
      <span />
      <i />
      <i />
      <i />
    </div>
  );
}

function ModalErrorBanner({
  message,
  onDismiss,
}: {
  message: string | null;
  onDismiss: () => void;
}) {
  if (!message) return null;
  return (
    <div className="status-banner error" role="alert">
      <span>{message}</span>
      <div className="banner-actions">
        <button type="button" onClick={onDismiss} aria-label="Dismiss error">
          <Icon name="close" size={14} />
        </button>
      </div>
    </div>
  );
}

function formatLocationCode(loc: LocationRecord | null): string {
  if (!loc) return "Unassigned";
  return loc.compartment
    ? `${loc.cabinet} / ${loc.drawer} / ${loc.compartment}`
    : `${loc.cabinet} / ${loc.drawer}`;
}

function bandColorClass(color: string): string {
  const normalized = color.trim().toLowerCase();
  if (normalized === "grey") return "gray";
  return VALID_BAND_COLORS.has(normalized) ? normalized : "black";
}

function parseFormattedResistance(result: ResistorScanResponse): {
  resistance: string;
  tolerance: string;
} {
  const raw = result.formatted_value.trim();
  const [resPart, tolPart] = raw.split("±");
  const resistance = (resPart ?? "").trim() || `${result.value_ohms} Ω`;
  const tolerance = tolPart ? `±${tolPart.trim()}` : `±${result.tolerance_pct}%`;
  return { resistance, tolerance };
}

function escapeCsvCell(value: string | number): string {
  const str = String(value);
  return /[",\n\r]/.test(str) ? `"${str.replace(/"/g, '""')}"` : str;
}

export default function App() {
  const [view, setView] = useState<View>("inventory");
  const [parts, setParts] = useState<ComponentRecord[]>([]);
  const [locations, setLocations] = useState<LocationRecord[]>([]);
  const [projects, setProjects] = useState<ProjectRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);
  const [modalError, setModalError] = useState<string | null>(null);
  const [lastSyncedAt, setLastSyncedAt] = useState<string | null>(null);

  // Inventory filters
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All categories");
  const [lowOnly, setLowOnly] = useState(false);

  // Modals
  const [componentModalOpen, setComponentModalOpen] = useState(false);
  const [editingPart, setEditingPart] = useState<ComponentRecord | null>(null);
  const [componentDraft, setComponentDraft] = useState<ComponentDraft | null>(null);
  const [locationModalOpen, setLocationModalOpen] = useState(false);
  const [projectModalOpen, setProjectModalOpen] = useState(false);

  const searchInputRef = useRef<HTMLInputElement | null>(null);

  const flashBanner = useCallback((tone: "error" | "success", text: string) => {
    setBanner({ tone, text });
  }, []);

  const navigate = useCallback(
    (nextView: View) => {
      if (nextView !== view) {
        setBanner((prev) =>
          prev && !(prev.tone === "error" && prev.text.includes("Backend")) ? null : prev,
        );
      }
      setView(nextView);
    },
    [view],
  );

  const refreshAll = useCallback(async () => {
    setLoading(true);
    try {
      const [, locs, comps, projs] = await Promise.all([
        checkHealth(),
        listLocations(),
        listComponents({ limit: 200 }),
        listProjects(),
      ]);
      setApiOnline(true);
      setLocations(locs);
      setParts(comps);
      setProjects(projs);
      setLastSyncedAt(
        new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      );
      setBanner((prev) => (prev?.tone === "error" && prev.text.includes("Backend") ? null : prev));
    } catch (err) {
      setApiOnline(false);
      flashBanner(
        "error",
        err instanceof Error
          ? `Backend unreachable: ${err.message}`
          : "Backend unreachable. Start FastAPI on port 8000.",
      );
    } finally {
      setLoading(false);
    }
  }, [flashBanner]);

  const refreshComponentsAndProjects = useCallback(async () => {
    const [comps, projs] = await Promise.all([listComponents({ limit: 200 }), listProjects()]);
    setParts(comps);
    setProjects(projs);
    setLastSyncedAt(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }));
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    if (banner?.tone !== "success") return;
    const timer = window.setTimeout(() => {
      setBanner(null);
    }, 5000);
    return () => window.clearTimeout(timer);
  }, [banner]);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        navigate("inventory");
        requestAnimationFrame(() => searchInputRef.current?.focus());
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [navigate]);

  const lowCount = useMemo(() => parts.filter((part) => part.is_low_stock).length, [parts]);
  const totalUnits = useMemo(() => parts.reduce((sum, part) => sum + part.quantity, 0), [parts]);
  const totalValue = useMemo(
    () => parts.reduce((sum, part) => sum + part.quantity * part.unit_price, 0),
    [parts],
  );
  const readyProjectsCount = useMemo(() => projects.filter((p) => p.can_build).length, [projects]);

  const categoryOptions = useMemo(() => {
    const set = new Set<string>([...KNOWN_CATEGORIES, ...parts.map((p) => p.category)]);
    return [...set].sort();
  }, [parts]);

  const filteredParts = useMemo(
    () =>
      parts.filter((part) => {
        const needle = query.trim().toLowerCase();
        const matchesSearch =
          !needle ||
          `${part.name} ${part.category} ${part.package_type} ${formatLocationCode(part.location)}`
            .toLowerCase()
            .includes(needle);
        const matchesCategory = category === "All categories" || part.category === category;
        const matchesStock = !lowOnly || part.is_low_stock;
        return matchesSearch && matchesCategory && matchesStock;
      }),
    [parts, query, category, lowOnly],
  );

  function openNewComponentModal(draft?: ComponentDraft) {
    setModalError(null);
    setEditingPart(null);
    setComponentDraft(draft ?? null);
    setComponentModalOpen(true);
  }

  function openEditComponentModal(part: ComponentRecord) {
    setModalError(null);
    setEditingPart(part);
    setComponentDraft(null);
    setComponentModalOpen(true);
  }

  function closeComponentModal() {
    setModalError(null);
    setComponentModalOpen(false);
    setEditingPart(null);
    setComponentDraft(null);
  }

  async function handleAdjustStock(id: number, amount: number) {
    try {
      const updated = await adjustComponentStock(id, amount);
      setParts((current) => current.map((part) => (part.id === id ? updated : part)));
      const projs = await listProjects();
      setProjects(projs);
      setBanner(null);
    } catch (err) {
      flashBanner("error", err instanceof Error ? err.message : "Failed to adjust stock.");
    }
  }

  async function handleSaveComponent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setModalError(null);
    const data = new FormData(event.currentTarget);
    const name = String(data.get("name") || "").trim();
    const categoryVal = String(data.get("category") || "").trim();
    const packageType = String(data.get("package_type") || "").trim();
    const quantity = Number(data.get("quantity"));
    const minThreshold = Number(data.get("min_threshold"));
    const unitPrice = Number(data.get("unit_price"));
    const locationRaw = String(data.get("location_id") || "").trim();
    const locationId = locationRaw ? Number(locationRaw) : null;

    if (!name) {
      setModalError("Component name is required.");
      return;
    }

    try {
      if (editingPart) {
        await updateComponent(editingPart.id, {
          name,
          category: categoryVal,
          package_type: packageType,
          min_threshold: minThreshold,
          unit_price: unitPrice,
          location_id: locationId,
        });
        const delta = quantity - editingPart.quantity;
        if (delta !== 0) {
          await adjustComponentStock(editingPart.id, delta);
        }
        flashBanner("success", `Updated "${name}".`);
      } else {
        await createComponent({
          name,
          category: categoryVal,
          package_type: packageType,
          quantity,
          min_threshold: minThreshold,
          unit_price: unitPrice,
          location_id: locationId,
        });
        flashBanner("success", `Added "${name}" to inventory.`);
        setView("inventory");
      }
      await refreshComponentsAndProjects();
      closeComponentModal();
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Could not save component.");
    }
  }

  async function handleDeleteComponent(part: ComponentRecord) {
    if (!window.confirm(`Delete "${part.name}"?`)) return;
    setModalError(null);
    try {
      await deleteComponent(part.id);
      await refreshComponentsAndProjects();
      closeComponentModal();
      flashBanner("success", `Deleted "${part.name}".`);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Could not delete component.");
    }
  }

  async function handleCreateLocation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setModalError(null);
    const data = new FormData(event.currentTarget);
    const cabinet = String(data.get("cabinet") || "").trim();
    const drawer = String(data.get("drawer") || "").trim();
    const compartmentRaw = String(data.get("compartment") || "").trim();
    try {
      const created = await createLocation({
        cabinet,
        drawer,
        compartment: compartmentRaw || null,
      });
      setLocations(await listLocations());
      setModalError(null);
      setLocationModalOpen(false);
      flashBanner("success", `Created location ${formatLocationCode(created)}.`);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Could not create location.");
    }
  }

  async function handleDeleteLocation(loc: LocationRecord) {
    if (!window.confirm(`Delete empty location "${formatLocationCode(loc)}"?`)) return;
    try {
      await deleteLocation(loc.id);
      setLocations(await listLocations());
      flashBanner("success", `Deleted ${formatLocationCode(loc)}.`);
    } catch (err) {
      flashBanner("error", err instanceof Error ? err.message : "Could not delete location.");
    }
  }

  async function handleBuildProject(project: ProjectRecord) {
    try {
      const result = await buildProject(project.id);
      await refreshComponentsAndProjects();
      flashBanner("success", result.message);
    } catch (err) {
      flashBanner("error", err instanceof Error ? err.message : "Build execution failed.");
    }
  }

  async function handleDeleteProject(project: ProjectRecord) {
    if (!window.confirm(`Delete project "${project.name}"?`)) return;
    try {
      await deleteProject(project.id);
      setProjects(await listProjects());
      flashBanner("success", `Deleted project "${project.name}".`);
    } catch (err) {
      flashBanner("error", err instanceof Error ? err.message : "Could not delete project.");
    }
  }

  async function handleCreateProject(payload: {
    name: string;
    description: string | null;
    items: { component_id: number; quantity_required: number }[];
  }) {
    setModalError(null);
    try {
      const created = await createProject(payload);
      setProjects(await listProjects());
      setModalError(null);
      setProjectModalOpen(false);
      flashBanner("success", `Created project "${created.name}".`);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Could not create project.");
    }
  }

  function handleExportCsv() {
    const header = [
      "ID",
      "Name",
      "Category",
      "Package",
      "Location",
      "Quantity",
      "Min Threshold",
      "Unit Price (USD)",
      "Low Stock",
    ];
    const rows = filteredParts.map((part) => [
      part.id,
      part.name,
      part.category,
      part.package_type,
      formatLocationCode(part.location),
      part.quantity,
      part.min_threshold,
      part.unit_price.toFixed(2),
      part.is_low_stock ? "Yes" : "No",
    ]);
    const csv = [header, ...rows].map((row) => row.map(escapeCsvCell).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "maker-inventory.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  function handleAddFromScan(resistance: string, tolerance: string) {
    const defaultResistorLoc =
      locations.find((loc) => loc.cabinet.toLowerCase().includes("cabinet a")) ?? locations[0];
    openNewComponentModal({
      name: `${resistance.trim()} Resistor 1/4W ${tolerance.trim()}`.trim(),
      category: "Resistor",
      package_type: "Through-Hole",
      quantity: 10,
      min_threshold: 25,
      unit_price: 0.02,
      location_id: defaultResistorLoc?.id ?? null,
    });
  }

  const title = {
    inventory: "Component inventory",
    storage: "Storage map",
    projects: "Build projects",
    scanner: "Resistor scanner",
  }[view];
  const subtitle = {
    inventory: "Track stock, sourcing, and the exact location of every part.",
    storage: "A live map of cabinets, drawers, and compartments.",
    projects: "Know what you can build before you reach for a soldering iron.",
    scanner: "Upload a resistor photo and verify color bands before adding to stock.",
  }[view];

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <LogoMark />
          <span>
            Maker<em>Inventory</em>
          </span>
        </div>
        <nav aria-label="Main navigation">
          <p className="nav-label">Workspace</p>
          {(["inventory", "storage", "projects", "scanner"] as View[]).map((item) => (
            <button
              key={item}
              className={view === item ? "active" : ""}
              onClick={() => navigate(item)}
            >
              <Icon name={item} />
              <span>
                {
                  {
                    inventory: "Inventory",
                    storage: "Storage",
                    projects: "Projects",
                    scanner: "Scanner",
                  }[item]
                }
              </span>
              {item === "inventory" && <b>{parts.length}</b>}
              {item === "projects" && <b>{projects.length}</b>}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <div className={`sync-dot ${apiOnline === false ? "offline" : ""}`}>
            <span />{" "}
            {apiOnline === null
              ? "Connecting..."
              : apiOnline
                ? "PostgreSQL API live"
                : "API unreachable"}
          </div>
          <p>{lastSyncedAt ? `Synced at ${lastSyncedAt}` : "Checking /health"}</p>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <button
            className="mobile-brand"
            aria-label="Go to inventory"
            onClick={() => navigate("inventory")}
          >
            <LogoMark />
          </button>
          <button
            type="button"
            className="command-search"
            onClick={() => {
              navigate("inventory");
              requestAnimationFrame(() => searchInputRef.current?.focus());
            }}
          >
            <Icon name="search" size={17} />
            <span>Search inventory</span>
            <kbd>Ctrl K</kbd>
          </button>
          <div className="top-actions">
            <button
              className="icon-button badge-button"
              aria-label={`Show low stock items (${lowCount})`}
              title={`${lowCount} low-stock alert(s)`}
              onClick={() => {
                navigate("inventory");
                setLowOnly((current) => !current);
              }}
            >
              <Icon name="bell" />
              {lowCount > 0 && <span className="notif-count">{lowCount}</span>}
            </button>
            <span className="divider" />
            <div className="avatar">ML</div>
            <div className="account">
              <strong>Maker Lab</strong>
              <span>Admin workspace</span>
            </div>
          </div>
        </header>

        <div className="content">
          {banner && (
            <div className={`status-banner ${banner.tone}`} role="status">
              <span>{banner.text}</span>
              <div className="banner-actions">
                {banner.tone === "error" && apiOnline === false && (
                  <button type="button" onClick={() => void refreshAll()}>
                    Retry
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => setBanner(null)}
                  aria-label="Dismiss message"
                >
                  <Icon name="close" size={14} />
                </button>
              </div>
            </div>
          )}

          <section className="page-heading">
            <div>
              <span className="eyebrow">WORKSHOP / {view.toUpperCase()}</span>
              <h1>{title}</h1>
              <p>{subtitle}</p>
            </div>
            <button className="primary-button" onClick={() => openNewComponentModal()}>
              <Icon name="plus" size={17} /> Add component
            </button>
          </section>

          {view === "inventory" && (
            <>
              <section className="metrics">
                <Metric
                  label="Catalogued parts"
                  value={String(parts.length).padStart(2, "0")}
                  note={`${totalUnits.toLocaleString()} total units`}
                  tone="dark"
                />
                <Metric
                  label="Inventory value"
                  value={`$${totalValue.toFixed(2)}`}
                  note="At recorded unit cost"
                />
                <Metric
                  label="Low stock"
                  value={String(lowCount).padStart(2, "0")}
                  note="At or below threshold"
                  tone="warning"
                />
                <Metric
                  label="Active builds"
                  value={String(projects.length).padStart(2, "0")}
                  note={`${readyProjectsCount} ready to assemble`}
                />
              </section>

              <section className="panel inventory-panel">
                <div className="panel-bar">
                  <div>
                    <h2>All components</h2>
                    <span>
                      {loading
                        ? "Loading inventory..."
                        : `${filteredParts.length} of ${parts.length} records`}
                    </span>
                  </div>
                  <div className="filters">
                    <label className="search-input">
                      <Icon name="search" size={16} />
                      <input
                        ref={searchInputRef}
                        value={query}
                        onChange={(event) => setQuery(event.target.value)}
                        placeholder="Search parts"
                      />
                    </label>
                    <select
                      value={category}
                      onChange={(event) => setCategory(event.target.value)}
                      aria-label="Filter by category"
                    >
                      <option>All categories</option>
                      {categoryOptions.map((item) => (
                        <option key={item}>{item}</option>
                      ))}
                    </select>
                    <label className="toggle-row">
                      <input
                        type="checkbox"
                        checked={lowOnly}
                        onChange={(event) => setLowOnly(event.target.checked)}
                      />
                      <span className="toggle" /> Low stock
                    </label>
                  </div>
                </div>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Component</th>
                        <th>Category</th>
                        <th>Package</th>
                        <th>Location</th>
                        <th>On hand</th>
                        <th>Unit cost</th>
                        <th>Source</th>
                        <th />
                      </tr>
                    </thead>
                    <tbody>
                      {filteredParts.map((part) => (
                        <tr key={part.id}>
                          <td>
                            <div className="part-cell">
                              <span className="part-glyph">
                                <i />
                                <i />
                              </span>
                              <div>
                                <strong>{part.name}</strong>
                                <small>
                                  Min threshold: {part.min_threshold}
                                  {part.is_low_stock ? " · Low stock" : ""}
                                </small>
                              </div>
                            </div>
                          </td>
                          <td>
                            <span className="category-chip">{part.category}</span>
                          </td>
                          <td className="mono">{part.package_type}</td>
                          <td>
                            <span className="location">{formatLocationCode(part.location)}</span>
                          </td>
                          <td>
                            <div className="stock-control">
                              <button
                                onClick={() => void handleAdjustStock(part.id, -1)}
                                disabled={part.quantity <= 0}
                                aria-label={`Decrease ${part.name}`}
                              >
                                <Icon name="minus" size={13} />
                              </button>
                              <strong className={part.is_low_stock ? "low" : ""}>
                                {part.quantity}
                              </strong>
                              <button
                                onClick={() => void handleAdjustStock(part.id, 1)}
                                aria-label={`Increase ${part.name}`}
                              >
                                <Icon name="plus" size={13} />
                              </button>
                            </div>
                          </td>
                          <td className="mono">${part.unit_price.toFixed(2)}</td>
                          <td>
                            <div className="vendor-links">
                              {Object.entries(part.supplier_links).map(([key, url]) => (
                                <a
                                  key={key}
                                  href={url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                >
                                  {VENDOR_LABELS[key] ?? key}
                                </a>
                              ))}
                            </div>
                          </td>
                          <td>
                            <button
                              className="row-arrow"
                              onClick={() => openEditComponentModal(part)}
                              aria-label={`Edit ${part.name}`}
                              title="Edit or delete component"
                            >
                              <Icon name="arrow" size={16} />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {!loading && filteredParts.length === 0 && (
                  <div className="empty-state">No components match those filters.</div>
                )}
                <div className="table-foot">
                  <span>
                    {lastSyncedAt
                      ? `Inventory synced from PostgreSQL at ${lastSyncedAt}`
                      : "Waiting for backend sync"}
                  </span>
                  <button type="button" onClick={handleExportCsv}>
                    Export CSV
                  </button>
                </div>
              </section>
            </>
          )}

          {view === "storage" && (
            <StorageView
              locations={locations}
              parts={parts}
              onNewLocation={() => {
                setModalError(null);
                setLocationModalOpen(true);
              }}
              onDeleteLocation={handleDeleteLocation}
              onEditPart={openEditComponentModal}
            />
          )}

          {view === "projects" && (
            <ProjectsView
              projects={projects}
              onBuild={handleBuildProject}
              onDelete={handleDeleteProject}
              onNewProject={() => {
                setModalError(null);
                setProjectModalOpen(true);
              }}
            />
          )}

          {view === "scanner" && (
            <ScannerView
              onAddToInventory={handleAddFromScan}
              onError={(msg) => flashBanner("error", msg)}
            />
          )}
        </div>
      </main>

      {componentModalOpen && (
        <ComponentModal
          locations={locations}
          categoryOptions={categoryOptions}
          editingPart={editingPart}
          draft={componentDraft}
          error={modalError}
          onDismissError={() => setModalError(null)}
          onClose={closeComponentModal}
          onSubmit={handleSaveComponent}
          onDelete={editingPart ? () => void handleDeleteComponent(editingPart) : undefined}
        />
      )}

      {locationModalOpen && (
        <LocationModal
          error={modalError}
          onDismissError={() => setModalError(null)}
          onClose={() => {
            setModalError(null);
            setLocationModalOpen(false);
          }}
          onSubmit={handleCreateLocation}
        />
      )}

      {projectModalOpen && (
        <ProjectModal
          parts={parts}
          error={modalError}
          onDismissError={() => setModalError(null)}
          onClose={() => {
            setModalError(null);
            setProjectModalOpen(false);
          }}
          onSubmit={handleCreateProject}
        />
      )}
    </div>
  );
}

function Metric({
  label,
  value,
  note,
  tone = "",
}: {
  label: string;
  value: string;
  note: string;
  tone?: string;
}) {
  return (
    <article className={`metric ${tone}`}>
      <div>
        <span>{label}</span>
        <strong>{value}</strong>
      </div>
      <p>{note}</p>
    </article>
  );
}

function StorageView({
  locations,
  parts,
  onNewLocation,
  onDeleteLocation,
  onEditPart,
}: {
  locations: LocationRecord[];
  parts: ComponentRecord[];
  onNewLocation: () => void;
  onDeleteLocation: (loc: LocationRecord) => void;
  onEditPart: (part: ComponentRecord) => void;
}) {
  const cabinets = useMemo(() => {
    const grouped = new Map<string, LocationRecord[]>();
    for (const loc of locations) {
      const list = grouped.get(loc.cabinet) ?? [];
      list.push(loc);
      grouped.set(loc.cabinet, list);
    }
    return [...grouped.entries()].map(([name, locs], idx) => {
      const ids = new Set(locs.map((l) => l.id));
      const cabParts = parts.filter((p) => p.location_id !== null && ids.has(p.location_id));
      const palette = ["amber", "blue", "green"][idx % 3];
      return {
        name,
        color: palette,
        locs,
        partCount: cabParts.length,
        unitCount: cabParts.reduce((s, p) => s + p.quantity, 0),
      };
    });
  }, [locations, parts]);

  const [selectedCabinet, setSelectedCabinet] = useState<string>("");
  const [selectedLocationId, setSelectedLocationId] = useState<number | null>(null);
  const [drawerParts, setDrawerParts] = useState<ComponentRecord[]>([]);
  const [drawerLoading, setDrawerLoading] = useState(false);

  const activeCabinet = cabinets.find((c) => c.name === selectedCabinet) ?? cabinets[0] ?? null;

  useEffect(() => {
    if (!activeCabinet) {
      setSelectedLocationId(null);
      return;
    }
    const stillExists = activeCabinet.locs.some((l) => l.id === selectedLocationId);
    if (!stillExists) {
      setSelectedLocationId(activeCabinet.locs[0]?.id ?? null);
    }
  }, [activeCabinet, selectedLocationId]);

  useEffect(() => {
    if (selectedLocationId === null) {
      setDrawerParts([]);
      return;
    }
    let cancelled = false;
    setDrawerLoading(true);
    listComponents({ location_id: selectedLocationId, limit: 200 })
      .then((rows) => {
        if (!cancelled) setDrawerParts(rows);
      })
      .catch(() => {
        if (!cancelled) setDrawerParts([]);
      })
      .finally(() => {
        if (!cancelled) setDrawerLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedLocationId, parts]);

  const selectedLocation = activeCabinet?.locs.find((l) => l.id === selectedLocationId) ?? null;

  if (cabinets.length === 0) {
    return (
      <section className="panel cabinet-detail">
        <div className="empty-state">
          No storage locations in PostgreSQL yet.
          <div style={{ marginTop: 14 }}>
            <button className="primary-button" onClick={onNewLocation}>
              <Icon name="plus" size={15} /> Create first location
            </button>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="storage-layout">
      <div className="cabinet-list">
        {cabinets.map((cabinet) => (
          <button
            key={cabinet.name}
            className={activeCabinet?.name === cabinet.name ? "selected" : ""}
            onClick={() => setSelectedCabinet(cabinet.name)}
          >
            <span className={`cabinet-icon ${cabinet.color}`}>
              <Icon name="storage" size={21} />
            </span>
            <span>
              <strong>{cabinet.name}</strong>
              <small>{cabinet.locs.length} drawers</small>
            </span>
            <span className="capacity">{cabinet.partCount} SKUs</span>
            <Icon name="arrow" size={16} />
          </button>
        ))}
        <div className="storage-note">
          <span>TIP</span>
          <p>
            Select any drawer on the right to query its assigned components directly from
            PostgreSQL.
          </p>
        </div>
      </div>

      {activeCabinet && (
        <div className="panel cabinet-detail">
          <div className="cabinet-head">
            <div>
              <span className="eyebrow">PHYSICAL STORAGE</span>
              <h2>{activeCabinet.name}</h2>
              <p>
                {activeCabinet.locs.length} drawers · {activeCabinet.partCount} SKUs ·{" "}
                {activeCabinet.unitCount.toLocaleString()} units
              </p>
            </div>
            <button className="secondary-button" onClick={onNewLocation}>
              <Icon name="plus" size={15} /> New drawer
            </button>
          </div>

          <div className="drawer-grid">
            {activeCabinet.locs.map((loc) => {
              const count = parts.filter((p) => p.location_id === loc.id).length;
              const isSelected = loc.id === selectedLocationId;
              return (
                <article
                  key={loc.id}
                  className={`drawer-card ${isSelected ? "active-drawer" : ""}`}
                  onClick={() => setSelectedLocationId(loc.id)}
                >
                  <div className="drawer-title">
                    <div>
                      <span>{loc.drawer}</span>
                      <strong>{loc.compartment || "General bin"}</strong>
                    </div>
                    <span>{count} SKUs</span>
                  </div>
                  <div className="drawer-foot drawer-actions">
                    <span>{formatLocationCode(loc)}</span>
                    <button
                      type="button"
                      className="inline-link-btn"
                      disabled={count > 0}
                      title={
                        count > 0
                          ? "Move or delete parts before deleting this drawer"
                          : "Delete empty drawer"
                      }
                      onClick={(event) => {
                        event.stopPropagation();
                        onDeleteLocation(loc);
                      }}
                    >
                      {count > 0 ? "Occupied" : "Delete"}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>

          {selectedLocation && (
            <div className="drawer-contents">
              <div className="bom-head" style={{ padding: "18px 0 8px" }}>
                <span>Parts inside {formatLocationCode(selectedLocation)}</span>
                <span>{drawerLoading ? "Loading..." : `${drawerParts.length} items`}</span>
              </div>
              {drawerParts.length === 0 ? (
                <div className="drawer-empty">No components assigned to this location yet.</div>
              ) : (
                <div className="bom-list">
                  {drawerParts.map((part, idx) => (
                    <div
                      key={part.id}
                      className={`drawer-part-row ${part.is_low_stock ? "missing" : ""}`}
                      onClick={() => onEditPart(part)}
                    >
                      <span className="line-number">{String(idx + 1).padStart(2, "0")}</span>
                      <strong>
                        {part.name} <small className="muted-inline">({part.package_type})</small>
                      </strong>
                      <span className="bom-qty">
                        {part.quantity} / min {part.min_threshold}
                      </span>
                      <span className="status-icon">
                        {part.is_low_stock ? "!" : <Icon name="check" size={13} />}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

function ProjectsView({
  projects,
  onBuild,
  onDelete,
  onNewProject,
}: {
  projects: ProjectRecord[];
  onBuild: (project: ProjectRecord) => void;
  onDelete: (project: ProjectRecord) => void;
  onNewProject: () => void;
}) {
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set());

  function toggleExpand(id: number) {
    setExpandedIds((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  return (
    <section className="project-grid">
      {projects.map((project) => {
        const coveredCount = project.items.length - project.shortages.length;
        const progress =
          project.items.length > 0 ? Math.round((coveredCount / project.items.length) * 100) : 0;
        const isExpanded = expandedIds.has(project.id);

        return (
          <article className="panel project-card" key={project.id}>
            <div className="project-top">
              <div>
                <span className="project-code">PRJ-{String(project.id).padStart(3, "0")}</span>
                <h2>{project.name}</h2>
                <p>{project.description || "No description provided"}</p>
              </div>
              <span className={`readiness ${project.can_build ? "ready" : "blocked"}`}>
                {project.can_build
                  ? "Ready to build"
                  : `${project.shortages.length} ${
                      project.shortages.length === 1 ? "part" : "parts"
                    } missing`}
              </span>
            </div>

            <div className="project-stats">
              <div>
                <span>Unit cost</span>
                <strong>${project.total_build_cost.toFixed(2)}</strong>
              </div>
              <div>
                <span>Stock coverage</span>
                <strong>{progress}%</strong>
              </div>
              <div>
                <span>Components</span>
                <strong>{project.items.length}</strong>
              </div>
            </div>

            <div className="progress">
              <i style={{ width: `${progress}%` }} />
            </div>

            <div className="bom-head">
              <span>Bill of materials</span>
              <span>Required / On hand</span>
            </div>

            <div className="bom-list">
              {project.items.map((item, index) => {
                const missing = item.missing_quantity > 0;
                return (
                  <div className={missing ? "missing" : ""} key={item.component_id}>
                    <span className="line-number">{String(index + 1).padStart(2, "0")}</span>
                    <div>
                      <strong>{item.component.name}</strong>
                      {isExpanded && (
                        <div className="bom-meta">
                          <span>
                            {formatLocationCode(item.component.location)} · Line cost $
                            {item.line_cost.toFixed(2)}
                          </span>
                        </div>
                      )}
                      {missing && (
                        <div className="vendor-links compact">
                          <span>Short {item.missing_quantity}:</span>
                          {Object.entries(item.component.supplier_links).map(([key, url]) => (
                            <a
                              key={key}
                              href={url}
                              target="_blank"
                              rel="noopener noreferrer"
                            >
                              {VENDOR_LABELS[key] ?? key}
                            </a>
                          ))}
                        </div>
                      )}
                    </div>
                    <span className="bom-qty">
                      {item.quantity_required} / {item.component.quantity}
                    </span>
                    <span className="status-icon">
                      {missing ? "!" : <Icon name="check" size={13} />}
                    </span>
                  </div>
                );
              })}
            </div>

            <div className="project-actions">
              <div className="project-actions-left">
                <button className="secondary-button" onClick={() => toggleExpand(project.id)}>
                  {isExpanded ? "Hide details" : "View BOM"}
                </button>
                <button
                  className="danger-icon-btn"
                  onClick={() => onDelete(project)}
                  aria-label={`Delete ${project.name}`}
                  title="Delete project"
                >
                  <Icon name="trash" size={15} />
                </button>
              </div>
              <button
                className="primary-button"
                disabled={!project.can_build}
                onClick={() => onBuild(project)}
              >
                {project.can_build ? "Build 1 unit" : "Shortage blocked"}
              </button>
            </div>
          </article>
        );
      })}

      <button className="new-project-card" onClick={onNewProject}>
        <span>
          <Icon name="plus" size={22} />
        </span>
        <strong>Create a project</strong>
        <small>Start a new bill of materials</small>
      </button>
    </section>
  );
}

function ScannerView({
  onAddToInventory,
  onError,
}: {
  onAddToInventory: (resistance: string, tolerance: string) => void;
  onError: (message: string) => void;
}) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<ResistorScanResponse | null>(null);
  const [resistanceInput, setResistanceInput] = useState("");
  const [toleranceInput, setToleranceInput] = useState("±5%");
  const [dragging, setDragging] = useState(false);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  async function processFile(file: File) {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    const nextUrl = URL.createObjectURL(file);
    setPreviewUrl(nextUrl);
    setFileName(file.name);
    setScanning(true);
    setResult(null);

    try {
      const decoded = await scanResistorImage(file);
      setResult(decoded);
      const parsed = parseFormattedResistance(decoded);
      setResistanceInput(parsed.resistance);
      setToleranceInput(parsed.tolerance);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Failed to decode resistor image.");
    } finally {
      setScanning(false);
    }
  }

  function handleFileSelect(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) {
      void processFile(file);
    }
    event.target.value = "";
  }

  function handleDrop(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      void processFile(file);
    }
  }

  function resetScanner() {
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    setPreviewUrl(null);
    setFileName(null);
    setResult(null);
    setResistanceInput("");
    setToleranceInput("±5%");
  }

  return (
    <section className="scanner-grid">
      <div className="panel scanner-source">
        <div className="section-title">
          <div>
            <span className="step">01</span>
            <h2>Upload resistor photo</h2>
          </div>
          <span>JPG, PNG, WEBP · 10 MB max</span>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          hidden
          onChange={handleFileSelect}
        />

        <button
          type="button"
          className={`dropzone ${previewUrl ? "scanned" : ""} ${dragging ? "dragging" : ""}`}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}
        >
          {previewUrl ? (
            <div className="uploaded-preview">
              <img src={previewUrl} alt={fileName ?? "Uploaded resistor"} />
              {scanning && <div className="scan-line" />}
            </div>
          ) : (
            <>
              <span className="upload-icon">
                <Icon name="upload" size={25} />
              </span>
              <strong>Drop a resistor image here</strong>
              <small>or click to choose a photo (e.g. 220_ohm.jpg, 1k_ohm.jpg, 10k_ohm.jpg)</small>
            </>
          )}
        </button>

        <div className="capture-options">
          <span>
            <i /> {fileName ? `Loaded: ${fileName}` : "Ready for upload (filename fallback mode)"}
          </span>
          <button type="button" onClick={() => fileInputRef.current?.click()}>
            {previewUrl ? "Choose another file" : "Browse files"}
          </button>
        </div>
      </div>

      <div className={`panel scan-result ${!result ? "waiting" : ""}`}>
        <div className="section-title">
          <div>
            <span className="step">02</span>
            <h2>Decoded result</h2>
          </div>
          <span>{scanning ? "Decoding..." : result ? "Verify before saving" : "Waiting for image"}</span>
        </div>

        {result ? (
          <>
            <div className="bands">
              {result.bands.map((band, index) => (
                <span key={`${band}-${index}`} className={bandColorClass(band)}>
                  {band}
                </span>
              ))}
            </div>
            <div className="resistance">
              <span>RESISTANCE</span>
              <strong>{result.formatted_value}</strong>
              <p>{result.value_ohms.toLocaleString()} ohms</p>
            </div>
            <div className="result-form">
              <label>
                Resistance
                <input
                  value={resistanceInput}
                  onChange={(event) => setResistanceInput(event.target.value)}
                />
              </label>
              <label>
                Tolerance
                <select
                  value={toleranceInput}
                  onChange={(event) => setToleranceInput(event.target.value)}
                >
                  <option>±1%</option>
                  <option>±2%</option>
                  <option>±5%</option>
                  <option>±10%</option>
                </select>
              </label>
            </div>
            <div className="result-note">
              <Icon name="check" size={15} />
              <span>
                <strong>Human-in-the-loop check</strong>Adjust the value above if needed before
                saving to inventory.
              </span>
            </div>
            <button
              type="button"
              className="primary-button full"
              onClick={() => onAddToInventory(resistanceInput, toleranceInput)}
            >
              <Icon name="plus" size={16} /> Add to inventory
            </button>
            <button type="button" className="text-button" onClick={resetScanner}>
              Scan another component
            </button>
          </>
        ) : (
          <div className="waiting-state">
            <div className="scan-corners">
              <span />
              <span />
              <span />
              <span />
            </div>
            <strong>{scanning ? "Analyzing upload..." : "No reading yet"}</strong>
            <p>
              Upload a JPEG, PNG, or WEBP resistor image to preview its EIA color bands and decoded
              resistance.
            </p>
          </div>
        )}
      </div>
    </section>
  );
}

function ComponentModal({
  locations,
  categoryOptions,
  editingPart,
  draft,
  error,
  onDismissError,
  onClose,
  onSubmit,
  onDelete,
}: {
  locations: LocationRecord[];
  categoryOptions: string[];
  editingPart: ComponentRecord | null;
  draft: ComponentDraft | null;
  error: string | null;
  onDismissError: () => void;
  onClose: () => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  onDelete?: () => void;
}) {
  const pkgChoices = useMemo(() => {
    const set = new Set<string>(PACKAGE_OPTIONS);
    if (editingPart?.package_type) set.add(editingPart.package_type);
    if (draft?.package_type) set.add(draft.package_type);
    return [...set];
  }, [editingPart, draft]);

  const initialName = editingPart?.name ?? draft?.name ?? "";
  const initialCategory =
    editingPart?.category ?? draft?.category ?? categoryOptions[0] ?? "Resistor";
  const initialPkg = editingPart?.package_type ?? draft?.package_type ?? "Through-Hole";
  const initialQty = editingPart?.quantity ?? draft?.quantity ?? 100;
  const initialThreshold = editingPart?.min_threshold ?? draft?.min_threshold ?? 20;
  const initialPrice = editingPart?.unit_price ?? draft?.unit_price ?? 0.05;
  const initialLocation = editingPart?.location_id ?? draft?.location_id ?? "";

  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <form className="modal" onSubmit={onSubmit}>
        <div className="modal-head">
          <div>
            <span className="eyebrow">
              {editingPart ? "UPDATE INVENTORY RECORD" : "NEW INVENTORY RECORD"}
            </span>
            <h2>{editingPart ? "Edit component" : "Add a component"}</h2>
            <p>Log the part, threshold, and physical location.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close">
            <Icon name="close" />
          </button>
        </div>
        <ModalErrorBanner message={error} onDismiss={onDismissError} />
        <div className="form-grid">
          <label className="wide">
            Component name
            <input
              name="name"
              required
              defaultValue={initialName}
              placeholder="e.g. 10kΩ Resistor 1/4W"
              autoFocus
            />
          </label>
          <label>
            Category
            <select name="category" defaultValue={initialCategory}>
              {categoryOptions.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <label>
            Package
            <select name="package_type" defaultValue={initialPkg}>
              {pkgChoices.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <label>
            Current quantity
            <input name="quantity" type="number" min="0" required defaultValue={initialQty} />
          </label>
          <label>
            Low stock at
            <input
              name="min_threshold"
              type="number"
              min="0"
              required
              defaultValue={initialThreshold}
            />
          </label>
          <label>
            Unit price ($)
            <input
              name="unit_price"
              type="number"
              min="0"
              step="0.01"
              required
              defaultValue={initialPrice}
            />
          </label>
          <label className="wide">
            Storage location
            <select
              name="location_id"
              defaultValue={initialLocation === null ? "" : String(initialLocation)}
            >
              <option value="">Unassigned</option>
              {locations.map((loc) => (
                <option key={loc.id} value={String(loc.id)}>
                  {formatLocationCode(loc)}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="modal-actions split">
          <div>
            {onDelete && (
              <button type="button" className="danger-button" onClick={onDelete}>
                <Icon name="trash" size={14} /> Delete
              </button>
            )}
          </div>
          <div className="modal-actions-right">
            <button type="button" className="secondary-button" onClick={onClose}>
              Cancel
            </button>
            <button className="primary-button" type="submit">
              {editingPart ? "Save changes" : "Save component"}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}

function LocationModal({
  error,
  onDismissError,
  onClose,
  onSubmit,
}: {
  error: string | null;
  onDismissError: () => void;
  onClose: () => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <form className="modal" onSubmit={onSubmit}>
        <div className="modal-head">
          <div>
            <span className="eyebrow">PHYSICAL STORAGE</span>
            <h2>Add storage location</h2>
            <p>Create a cabinet, drawer, and optional compartment code.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close">
            <Icon name="close" />
          </button>
        </div>
        <ModalErrorBanner message={error} onDismiss={onDismissError} />
        <div className="form-grid">
          <label>
            Cabinet
            <input name="cabinet" required placeholder="e.g. Cabinet A" autoFocus />
          </label>
          <label>
            Drawer
            <input name="drawer" required placeholder="e.g. D5" />
          </label>
          <label className="wide">
            Compartment (optional)
            <input name="compartment" placeholder="e.g. C-05" />
          </label>
        </div>
        <div className="modal-actions">
          <button type="button" className="secondary-button" onClick={onClose}>
            Cancel
          </button>
          <button className="primary-button" type="submit">
            Create location
          </button>
        </div>
      </form>
    </div>
  );
}

function ProjectModal({
  parts,
  error,
  onDismissError,
  onClose,
  onSubmit,
}: {
  parts: ComponentRecord[];
  error: string | null;
  onDismissError: () => void;
  onClose: () => void;
  onSubmit: (payload: {
    name: string;
    description: string | null;
    items: { component_id: number; quantity_required: number }[];
  }) => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [rows, setRows] = useState<{ component_id: string; quantity_required: string }[]>([
    { component_id: parts[0] ? String(parts[0].id) : "", quantity_required: "1" },
  ]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const items = rows
      .filter((r) => r.component_id && Number(r.quantity_required) > 0)
      .map((r) => ({
        component_id: Number(r.component_id),
        quantity_required: Number(r.quantity_required),
      }));
    if (!name.trim() || items.length === 0) return;
    onSubmit({
      name: name.trim(),
      description: description.trim() || null,
      items,
    });
  }

  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <form className="modal" onSubmit={handleSubmit}>
        <div className="modal-head">
          <div>
            <span className="eyebrow">NEW BILL OF MATERIALS</span>
            <h2>Create a project</h2>
            <p>Link inventory components and target quantities per unit build.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close">
            <Icon name="close" />
          </button>
        </div>
        <ModalErrorBanner message={error} onDismiss={onDismissError} />
        <div className="form-grid">
          <label className="wide">
            Project name
            <input
              required
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="e.g. USB-C LiPo Charger"
              autoFocus
            />
          </label>
          <label className="wide">
            Description (optional)
            <input
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Rev 1.0 power module"
            />
          </label>
          <div className="bom-builder wide-block">
            <div className="bom-builder-head">
              <span>BOM Components</span>
              <button
                type="button"
                className="inline-link-btn"
                onClick={() =>
                  setRows((current) => [
                    ...current,
                    { component_id: parts[0] ? String(parts[0].id) : "", quantity_required: "1" },
                  ])
                }
              >
                + Add line
              </button>
            </div>
            {rows.map((row, idx) => (
              <div className="bom-builder-row" key={idx}>
                <select
                  value={row.component_id}
                  onChange={(event) =>
                    setRows((current) =>
                      current.map((item, i) =>
                        i === idx ? { ...item, component_id: event.target.value } : item,
                      ),
                    )
                  }
                >
                  {parts.map((part) => (
                    <option key={part.id} value={String(part.id)}>
                      {part.name} ({part.quantity} in stock)
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min="1"
                  required
                  value={row.quantity_required}
                  onChange={(event) =>
                    setRows((current) =>
                      current.map((item, i) =>
                        i === idx ? { ...item, quantity_required: event.target.value } : item,
                      ),
                    )
                  }
                />
                <button
                  type="button"
                  className="danger-icon-btn"
                  disabled={rows.length === 1}
                  onClick={() => setRows((current) => current.filter((_, i) => i !== idx))}
                  aria-label="Remove BOM line"
                >
                  <Icon name="close" size={14} />
                </button>
              </div>
            ))}
          </div>
        </div>
        <div className="modal-actions">
          <button type="button" className="secondary-button" onClick={onClose}>
            Cancel
          </button>
          <button className="primary-button" type="submit" disabled={parts.length === 0}>
            Create project
          </button>
        </div>
      </form>
    </div>
  );
}