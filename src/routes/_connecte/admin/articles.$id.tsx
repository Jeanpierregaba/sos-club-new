import { createFileRoute, Link, useRouter } from "@tanstack/react-router";
import { ArrowLeft, EyeOff, Loader2, Star } from "lucide-react";
import { useState } from "react";

import { Editeur } from "@/components/articles/Editeur";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { peutNational } from "@/lib/admin";
import {
  chargerArticleEquipe,
  chargerAxes,
  choisirUne,
  ErreurApi,
  MESSAGE_INDISPONIBLE,
  retirerArticleEquipe,
  type ArticleAuteur,
  type ArticleEquipe,
} from "@/lib/api/client";

export const Route = createFileRoute("/_connecte/admin/articles/$id")({
  gcTime: 0,
  loader: async ({ params }) => {
    const [article, axes] = await Promise.all([chargerArticleEquipe(params.id), chargerAxes()]);
    return { article, axes };
  },
  head: () => ({ meta: [{ title: "Article de l'équipe — Administration" }] }),
  errorComponent: ServiceIndisponible,
  component: ArticleDeLEquipe,
});

const MOTIF_MIN = 10;

function ArticleDeLEquipe() {
  const { article, axes } = Route.useLoaderData();
  const { admin } = Route.useRouteContext();
  const router = useRouter();
  const [actuel, setActuel] = useState<ArticleEquipe>(article);
  const [dialogue, setDialogue] = useState(false);
  const [motif, setMotif] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  // Incrémenté après un retrait du site : l'éditeur repart de l'article retiré.
  const [tour, setTour] = useState(0);

  const modifiable = peutNational(admin, "contenus", "modifier");
  const approbateur = peutNational(admin, "contenus", "approuver");
  const depublieur = peutNational(admin, "contenus", "depublier");

  async function agir(action: () => Promise<void>) {
    setErreur(null);
    setInfo(null);
    setEnCours(true);
    try {
      await action();
    } catch (e) {
      setErreur(e instanceof ErreurApi ? e.message : MESSAGE_INDISPONIBLE);
    } finally {
      setEnCours(false);
    }
  }

  const mettreALaUne = () =>
    agir(async () => {
      if (!actuel.adresse) return;
      await choisirUne(actuel.adresse);
      setActuel({ ...actuel, a_la_une: true });
      setInfo("L'article est à la une de l'accueil et du magazine.");
    });

  const retirer = () =>
    agir(async () => {
      const retire = await retirerArticleEquipe(actuel.id, actuel.version, motif.trim());
      setDialogue(false);
      setMotif("");
      await router.invalidate();
      setActuel(retire);
      setTour((t) => t + 1);
      setInfo("L'article est retiré du site. Tu peux le republier depuis l'éditeur.");
    });

  // L'éditeur garde son propre état ; on n'en reprend que ce qui change les actions de la page.
  const suivre = (a: ArticleAuteur) =>
    setActuel((ancien) => ({ ...ancien, ...a, a_la_une: a.en_ligne ? ancien.a_la_une : false }));

  return (
    <div className="space-y-4">
      <Link
        to="/admin/articles"
        className="inline-flex items-center gap-1.5 text-sm font-bold text-logo-blue"
      >
        <ArrowLeft className="size-4" /> Tous les articles
      </Link>

      {actuel.en_ligne && (approbateur || depublieur) && (
        <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-mist-soft p-4">
          {actuel.a_la_une ? (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-sun px-3 py-1 text-sm font-bold text-ink">
              <Star className="size-4" /> À la une
            </span>
          ) : (
            approbateur && (
              <Button
                variant="outline"
                className="h-11 rounded-full px-5 font-bold"
                disabled={enCours}
                onClick={mettreALaUne}
              >
                <Star className="size-4" /> Mettre à la une
              </Button>
            )
          )}
          {depublieur && (
            <Button
              variant="ghost"
              className="h-11 rounded-full px-5 font-bold text-logo-red"
              disabled={enCours}
              onClick={() => setDialogue(true)}
            >
              <EyeOff className="size-4" /> Retirer du site
            </Button>
          )}
        </div>
      )}
      {erreur && (
        <Alert variant="destructive">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}
      {info && (
        <Alert className="border-leaf/40 bg-leaf/10">
          <AlertDescription>{info}</AlertDescription>
        </Alert>
      )}

      {/* La clé remonte l'éditeur après un retrait du site : son état repart de l'article retiré. */}
      <Editeur
        key={`${actuel.id}-${tour}`}
        article={modifiable ? actuel : { ...actuel, modifiable: false, supprimable: false }}
        axes={axes}
        eleve={false}
        nature="equipe"
        droits={{
          publier: approbateur,
          soumettre: peutNational(admin, "contenus", "soumettre"),
        }}
        onArticle={suivre}
      />

      <Dialog open={dialogue} onOpenChange={setDialogue}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Retirer l'article du site</DialogTitle>
            <DialogDescription>
              Il disparaît du magazine, de l'accueil et de son adresse. Il pourra être republié à la
              même adresse.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <Label htmlFor="motif-retrait">Motif (gardé dans l'historique)</Label>
            <Textarea
              id="motif-retrait"
              value={motif}
              rows={3}
              maxLength={2000}
              onChange={(e) => setMotif(e.target.value)}
            />
            <p className="text-xs text-muted-foreground">Au moins {MOTIF_MIN} caractères.</p>
          </div>
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="outline" className="rounded-full" onClick={() => setDialogue(false)}>
              Annuler
            </Button>
            <Button
              variant="destructive"
              className="rounded-full"
              disabled={enCours || motif.trim().length < MOTIF_MIN}
              onClick={retirer}
            >
              {enCours && <Loader2 className="size-4 animate-spin" />} Retirer du site
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
