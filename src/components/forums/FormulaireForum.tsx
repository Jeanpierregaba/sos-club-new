import { Globe, Loader2, Lock } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  type AxePublic,
  type SujetForum,
  type VisibiliteForum,
} from "@/lib/api/client";
import { LIMITES_FORUM } from "@/lib/forums";

const champCls =
  "mt-1 block h-12 w-full rounded-xl border bg-white px-4 font-medium outline-none transition focus:border-logo-blue";

const CHOIX: { code: VisibiliteForum; titre: string; texte: string; icone: typeof Lock }[] = [
  {
    code: "prive",
    titre: "Privé",
    texte:
      "Réservé aux membres confirmés et aux encadreurs de ton club. Il ouvre aussitôt, et les messages paraissent sans validation : tu les animes avec tes collègues. L'équipe nationale peut les lire.",
    icone: Lock,
  },
  {
    code: "public",
    titre: "Public",
    texte:
      "Lu par tout le monde. L'équipe valide ton forum, puis chaque message avant sa parution. Les élèves confirmés et les encadreurs vérifiés de tous les clubs y écrivent.",
    icone: Globe,
  },
];

// Créer un forum (avec sa visibilité, qui ne changera plus) ou modifier son sujet (sans elle).
export function FormulaireForum({
  initial,
  axes,
  avecVisibilite = false,
  bouton,
  onEnvoi,
}: {
  initial?: SujetForum;
  axes: AxePublic[];
  avecVisibilite?: boolean;
  bouton: string;
  onEnvoi: (sujet: SujetForum, visibilite: VisibiliteForum) => Promise<unknown>;
}) {
  const [sujet, setSujet] = useState<SujetForum>(
    initial ?? { titre: "", axe_code: "", presentation: "" },
  );
  const [visibilite, setVisibilite] = useState<VisibiliteForum>("prive");
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const changer = (cle: keyof SujetForum, valeur: string) =>
    setSujet((avant) => ({ ...avant, [cle]: valeur }));

  async function envoyer(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setEnCours(true);
    try {
      await onEnvoi(sujet, visibilite);
    } catch (err) {
      setErreur(err instanceof ErreurApi ? err.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  }

  return (
    <form
      onSubmit={(e) => void envoyer(e)}
      className="space-y-5 rounded-[1.75rem] bg-white p-5 shadow-card md:p-8"
    >
      {avecVisibilite && (
        <fieldset>
          <legend className="text-sm font-bold">Qui lit ce forum ?</legend>
          <p className="text-sm text-muted-foreground">
            Ce choix ne change plus après la création.
          </p>
          <div className="mt-2 grid gap-3 sm:grid-cols-2">
            {CHOIX.map(({ code, titre, texte, icone: Icone }) => (
              <label
                key={code}
                className={`flex cursor-pointer gap-3 rounded-2xl p-4 ring-2 transition focus-within:ring-logo-blue ${
                  visibilite === code ? "bg-mist ring-logo-blue" : "ring-border"
                }`}
              >
                <input
                  type="radio"
                  name="visibilite"
                  value={code}
                  checked={visibilite === code}
                  onChange={() => setVisibilite(code)}
                  className="mt-1 size-4 shrink-0"
                />
                <span>
                  <span className="flex items-center gap-2 font-extrabold text-logo-blue">
                    <Icone aria-hidden className="size-4" /> {titre}
                  </span>
                  <span className="mt-1 block text-sm font-medium text-ink/80">{texte}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>
      )}
      <label className="block text-sm font-bold">
        Titre
        <input
          required
          minLength={5}
          maxLength={LIMITES_FORUM.titre}
          value={sujet.titre}
          onChange={(e) => changer("titre", e.target.value)}
          className={champCls}
        />
      </label>
      <label className="block text-sm font-bold">
        Axe
        <select
          required
          value={sujet.axe_code}
          onChange={(e) => changer("axe_code", e.target.value)}
          className={champCls}
        >
          <option value="">Choisis un axe</option>
          {axes.map((a) => (
            <option key={a.code} value={a.code}>
              {a.libelle}
            </option>
          ))}
        </select>
      </label>
      <label className="block text-sm font-bold">
        Présentation : le sujet, et ce que tu attends des participants
        <Textarea
          required
          minLength={20}
          maxLength={LIMITES_FORUM.presentation}
          rows={6}
          value={sujet.presentation}
          onChange={(e) => changer("presentation", e.target.value)}
          className="mt-1 font-medium"
        />
        <span className="mt-1 block text-xs font-medium text-muted-foreground">
          {sujet.presentation.length} / {LIMITES_FORUM.presentation} · 20 caractères au moins, sans
          numéro, adresse ni lien
        </span>
      </label>
      {erreur && (
        <Alert variant="destructive">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}
      <Button type="submit" disabled={enCours} className="h-12 rounded-full px-6 font-bold">
        {enCours && <Loader2 className="size-4 animate-spin" />}
        {bouton}
      </Button>
    </form>
  );
}
