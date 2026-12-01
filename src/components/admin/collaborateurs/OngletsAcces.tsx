import { Link } from "@tanstack/react-router";

const PAGES = [
  { to: "/admin/collaborateurs", libelle: "Collaborateurs", exact: true },
  { to: "/admin/collaborateurs/roles", libelle: "Rôles", exact: false },
] as const;

// La gestion des accès a deux parties (spec 059) : les personnes et les rôles.
export function OngletsAcces() {
  return (
    <nav aria-label="Gestion des accès" className="flex flex-wrap gap-2">
      {PAGES.map((p) => (
        <Link
          key={p.to}
          to={p.to}
          activeOptions={{ exact: p.exact, includeSearch: false }}
          className="rounded-full bg-white px-4 py-2 text-sm font-bold ring-1 ring-border transition hover:ring-night/30"
          activeProps={{ className: "!bg-night text-white !ring-night" }}
        >
          {p.libelle}
        </Link>
      ))}
    </nav>
  );
}
