import { libelleDroit } from "@/lib/admin";
import type { Catalogue, Droit } from "@/lib/api/client";

// Les droits ajoutés et retirés, en toutes lettres (spec 059).
export function EcartDroits({
  catalogue,
  ajoutes,
  retires,
}: {
  catalogue: Catalogue;
  ajoutes: Droit[];
  retires: Droit[];
}) {
  const groupes = [
    ["En plus", ajoutes],
    ["En moins", retires],
  ] as const;
  return (
    <dl className="mt-2 grid gap-1 text-sm font-medium">
      {groupes.map(
        ([titre, droits]) =>
          droits.length > 0 && (
            <div key={titre}>
              <dt className="inline font-bold">{titre} : </dt>
              <dd className="inline">{droits.map((d) => libelleDroit(d, catalogue)).join(", ")}</dd>
            </div>
          ),
      )}
    </dl>
  );
}
