import { ArrowLeft, ArrowRight, ImagePlus, Loader2, Replace, Star, Trash2 } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  envoyerPhoto,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  modifierPhoto,
  retirerPhoto,
  urlPhotoAuteur,
  type ArticleAuteur,
  type EnvoiPhoto,
  type Nature,
  type TaillePhoto,
} from "@/lib/api/client";

export const MAX_PHOTOS = 5;
export const OCTETS_MAX = 8 * 1024 * 1024;
export const TEXTE_ATTESTATION =
  "J'ai l'accord des personnes reconnaissables sur cette photo et, pour un élève mineur, celui de son parent ou tuteur.";
// Seuls ces formats : un iPhone convertit alors sa photo en JPEG avant l'envoi.
const FORMATS = "image/jpeg,image/png,image/webp";

export type PhotoGalerie = {
  id: string;
  legende?: string | null;
  couverture: boolean;
  ordre: number;
  largeur: number;
  hauteur: number;
  effacee: boolean;
};

// Ce que la galerie lit d'un sujet (un article de l'auteur, un aperçu de modération) : son identifiant, sa version
// et ses photos.
export type VueSujet<P extends PhotoGalerie = PhotoGalerie> = {
  id: string;
  version: number;
  photos: P[];
};

type ModificationPhoto = {
  version: number;
  legende?: string | null;
  couverture?: boolean;
  ordre?: number;
};

// Les appels de la galerie. `remplacer` est facultatif : sans lui, le bouton « Remplacer » n'apparaît pas.
export type OperationsPhotos<T> = {
  envoyer: (id: string, entree: EnvoiPhoto, progression: (f: number) => void) => Promise<T>;
  remplacer?: (
    id: string,
    photoId: string,
    entree: EnvoiPhoto,
    progression: (f: number) => void,
  ) => Promise<T>;
  modifier: (id: string, photoId: string, entree: ModificationPhoto) => Promise<T>;
  retirer: (id: string, photoId: string, version: number) => Promise<T>;
  url: (id: string, photoId: string, taille: TaillePhoto) => string;
};

// Les photos d'un article dans l'éditeur (spec 024) : une couverture et une galerie, 5 au plus. Chaque envoi exige
// l'attestation de l'auteur (Q8). Chaque opération renvoie l'article à jour, avec sa nouvelle version.
export function Photos({
  article,
  modifiable,
  onArticle,
  nature = "article",
}: {
  article: ArticleAuteur | null;
  modifiable: boolean;
  onArticle: (article: ArticleAuteur) => void;
  nature?: Nature;
}) {
  if (!article)
    return (
      <section className="rounded-3xl bg-card p-5 shadow-card sm:p-7">
        <h2 className="font-display text-xl text-ink">Photos</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          Enregistre d'abord ton brouillon : tu pourras ensuite ajouter jusqu'à {MAX_PHOTOS} photos.
        </p>
      </section>
    );
  return (
    <GaleriePhotos
      sujet={article}
      vue={(a) => a}
      modifiable={modifiable}
      onSujet={onArticle}
      operations={{
        envoyer: (id, entree, progression) => envoyerPhoto(id, entree, progression, nature),
        modifier: (id, photoId, entree) => modifierPhoto(id, photoId, entree, nature),
        retirer: (id, photoId, version) => retirerPhoto(id, photoId, version, nature),
        url: (id, photoId, taille) => urlPhotoAuteur(id, photoId, taille, nature),
      }}
    />
  );
}

// La galerie modifiable, commune à l'auteur et à l'équipe (spec 067).
export function GaleriePhotos<T, P extends PhotoGalerie = PhotoGalerie>({
  sujet,
  vue,
  modifiable,
  onSujet,
  operations,
  details,
  className = "space-y-4 rounded-3xl bg-card p-5 shadow-card sm:p-7",
}: {
  sujet: T;
  vue: (sujet: T) => VueSujet<P>;
  modifiable: boolean;
  onSujet: (sujet: T) => void;
  operations: OperationsPhotos<T>;
  // Ce que l'appelant ajoute sous chaque photo (l'attestation, pour l'équipe).
  details?: (photo: P) => ReactNode;
  className?: string;
}) {
  const [fichier, setFichier] = useState<File | null>(null);
  const [legende, setLegende] = useState("");
  const [couverture, setCouverture] = useState(false);
  const [attestation, setAttestation] = useState(false);
  const [aRemplacer, setARemplacer] = useState<string | null>(null);
  const [progression, setProgression] = useState<number | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [champ, setChamp] = useState(0);
  // Les actions passent l'une après l'autre, chacune avec la version la plus récente : enregistrer une légende
  // puis cliquer aussitôt sur « Retirer » ne donne jamais de conflit de version.
  const file = useRef<Promise<unknown>>(Promise.resolve());
  const courant = useRef(sujet);
  courant.current = sujet;

  const { id, photos } = vue(sujet);
  if (!modifiable && photos.length === 0) return null;
  const remplacee = aRemplacer ? photos.find((p) => p.id === aRemplacer) : undefined;

  function agir(action: (v: VueSujet<P>) => Promise<T>) {
    const suite = file.current.then(async () => {
      setErreur(null);
      setEnCours(true);
      try {
        const resultat = await action(vue(courant.current));
        courant.current = resultat;
        onSujet(resultat);
      } catch (e) {
        setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
      } finally {
        setEnCours(false);
        setProgression(null);
      }
    });
    file.current = suite;
    return suite;
  }

  const viderFormulaire = () => {
    setFichier(null);
    setLegende("");
    setCouverture(false);
    setAttestation(false);
    setARemplacer(null);
    setChamp((c) => c + 1);
  };

  const envoyer = () =>
    agir(async (v) => {
      if (!fichier) throw new ErreurApi(422, "Choisis une photo.");
      if (fichier.size > OCTETS_MAX)
        throw new ErreurApi(422, "Cette photo dépasse 8 Mo : réduis-la avant de l'envoyer.");
      const entree = { fichier, version: v.version, legende, couverture };
      // La photo visée, si elle est encore là : retirée entre-temps, l'envoi devient un ajout comme le formulaire.
      const resultat =
        remplacee && operations.remplacer
          ? await operations.remplacer(v.id, remplacee.id, entree, setProgression)
          : await operations.envoyer(v.id, entree, setProgression);
      viderFormulaire();
      return resultat;
    });

  // Échange l'ordre de deux photos voisines (la couverture reste en tête de la galerie publique).
  const deplacer = (index: number, sens: -1 | 1) => {
    const voisine = photos[index + sens];
    const photo = photos[index];
    if (!voisine || !photo) return;
    void agir(async (v) => {
      const premier = await operations.modifier(v.id, photo.id, {
        version: v.version,
        ordre: voisine.ordre,
      });
      return operations.modifier(v.id, voisine.id, {
        version: vue(premier).version,
        ordre: photo.ordre,
      });
    });
  };

  return (
    <section className={className}>
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="font-display text-xl text-ink">Photos</h2>
        <span className="text-xs text-muted-foreground">
          {photos.length} / {MAX_PHOTOS}
        </span>
      </div>

      {photos.length > 0 && (
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {photos.map((p, index) => (
            <li key={p.id} className="space-y-2">
              <div className="relative overflow-hidden rounded-2xl bg-mist">
                {p.effacee ? (
                  <p className="flex aspect-[4/3] items-center justify-center p-3 text-center text-xs text-muted-foreground">
                    Photo effacée
                  </p>
                ) : (
                  <img
                    src={operations.url(id, p.id, "vignette")}
                    alt={p.legende ?? "Photo de l'article"}
                    width={p.largeur}
                    height={p.hauteur}
                    loading="lazy"
                    className="aspect-[4/3] w-full object-cover"
                  />
                )}
                {p.couverture && (
                  <span className="absolute left-2 top-2 inline-flex items-center gap-1 rounded-full bg-white/95 px-2 py-0.5 text-xs font-bold text-ink">
                    <Star className="size-3 fill-sun text-sun" /> Couverture
                  </span>
                )}
              </div>
              {modifiable ? (
                <>
                  <Input
                    key={`${p.id}-${p.legende ?? ""}`}
                    defaultValue={p.legende ?? ""}
                    maxLength={200}
                    aria-label="Légende"
                    placeholder="Légende (facultative)"
                    disabled={enCours}
                    onBlur={(e) => {
                      const valeur = e.target.value.trim();
                      if (valeur !== (p.legende ?? ""))
                        void agir((v) =>
                          operations.modifier(v.id, p.id, {
                            version: v.version,
                            legende: valeur || null,
                          }),
                        );
                    }}
                    className="h-9 text-sm"
                  />
                  <div className="flex flex-wrap gap-1">
                    {!p.couverture && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={enCours}
                        onClick={() =>
                          agir((v) =>
                            operations.modifier(v.id, p.id, {
                              version: v.version,
                              couverture: true,
                            }),
                          )
                        }
                        className="h-8 rounded-full px-3 text-xs font-bold"
                      >
                        <Star className="size-3" /> En couverture
                      </Button>
                    )}
                    {photos.length > 1 && (
                      <>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          aria-label="Placer avant"
                          title="Placer avant"
                          disabled={enCours || index === 0}
                          onClick={() => deplacer(index, -1)}
                          className="h-8 rounded-full px-2"
                        >
                          <ArrowLeft className="size-3" />
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          aria-label="Placer après"
                          title="Placer après"
                          disabled={enCours || index === photos.length - 1}
                          onClick={() => deplacer(index, 1)}
                          className="h-8 rounded-full px-2"
                        >
                          <ArrowRight className="size-3" />
                        </Button>
                      </>
                    )}
                    {operations.remplacer && (
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={enCours}
                        aria-pressed={aRemplacer === p.id}
                        onClick={() => {
                          setARemplacer(aRemplacer === p.id ? null : p.id);
                          setCouverture(false);
                        }}
                        className="h-8 rounded-full px-3 text-xs font-bold"
                      >
                        <Replace className="size-3" /> Remplacer
                      </Button>
                    )}
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={enCours}
                      onClick={() => {
                        if (!window.confirm("Retirer cette photo de l'article ?")) return;
                        if (aRemplacer === p.id) setARemplacer(null);
                        void agir((v) => operations.retirer(v.id, p.id, v.version));
                      }}
                      className="h-8 rounded-full px-3 text-xs font-bold text-logo-red"
                    >
                      <Trash2 className="size-3" /> Retirer
                    </Button>
                  </div>
                </>
              ) : (
                p.legende && <p className="text-xs text-muted-foreground">{p.legende}</p>
              )}
              {details?.(p)}
            </li>
          ))}
        </ul>
      )}

      {modifiable && (photos.length < MAX_PHOTOS || remplacee) && (
        <div className="space-y-3 rounded-2xl border border-dashed p-4">
          <Label htmlFor={`photo-${id}`} className="flex items-center gap-2">
            {remplacee ? <Replace className="size-4" /> : <ImagePlus className="size-4" />}
            {remplacee
              ? `Remplacer la photo${remplacee.legende ? ` « ${remplacee.legende} »` : ""}`
              : "Ajouter une photo"}
          </Label>
          <Input
            key={champ}
            id={`photo-${id}`}
            type="file"
            accept={FORMATS}
            disabled={enCours}
            onChange={(e) => setFichier(e.target.files?.[0] ?? null)}
          />
          <Input
            value={legende}
            maxLength={200}
            onChange={(e) => setLegende(e.target.value)}
            placeholder={
              remplacee ? "Nouvelle légende (sinon, la légende actuelle)" : "Légende (facultative)"
            }
            aria-label="Légende de la nouvelle photo"
          />
          {!remplacee && (
            <label className="flex items-center gap-3 text-sm">
              <Checkbox checked={couverture} onCheckedChange={(v) => setCouverture(v === true)} />
              En faire la photo de couverture
            </label>
          )}
          <label className="flex items-start gap-3 rounded-xl bg-sun/15 p-3 text-sm font-semibold">
            <Checkbox
              checked={attestation}
              onCheckedChange={(v) => setAttestation(v === true)}
              className="mt-0.5"
            />
            <span>{TEXTE_ATTESTATION}</span>
          </label>
          {progression !== null && (
            <div
              role="progressbar"
              aria-label="Envoi de la photo"
              aria-valuenow={Math.round(progression * 100)}
              className="h-2 overflow-hidden rounded-full bg-mist"
            >
              <div
                className="h-full bg-primary transition-[width]"
                style={{ width: `${Math.round(progression * 100)}%` }}
              />
            </div>
          )}
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              className="rounded-full font-bold"
              disabled={!fichier || !attestation || enCours}
              onClick={envoyer}
            >
              {enCours ? (
                <Loader2 className="size-4 animate-spin" />
              ) : remplacee ? (
                <Replace className="size-4" />
              ) : (
                <ImagePlus className="size-4" />
              )}
              {remplacee ? "Remplacer la photo" : "Envoyer la photo"}
            </Button>
            {remplacee && (
              <Button
                type="button"
                variant="ghost"
                className="rounded-full font-bold"
                disabled={enCours}
                onClick={viderFormulaire}
              >
                Annuler
              </Button>
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            JPEG, PNG ou WebP, 8 Mo au plus. La photo est réduite et ses informations cachées
            (position, appareil) sont retirées.
          </p>
        </div>
      )}

      {erreur && (
        <Alert variant="destructive">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}
    </section>
  );
}
