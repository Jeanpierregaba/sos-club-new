import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Loader2, MessageCircle, Send, Trash2 } from "lucide-react";
import { useState } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useMoi } from "@/hooks/use-moi";
import { peut } from "@/lib/admin";
import {
  chargerAdminMoi,
  chargerCommentaires,
  chargerMesCommentaires,
  commenterArticle,
  ErreurApi,
  retirerCommentaireEquipe,
} from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { dateCourte } from "@/lib/dates";
import { m } from "@/paraglide/messages.js";

const LONGUEUR_MAX = 1000;
const CONFIRMATION = "Merci ! Ton commentaire est publié.";
const MOTIF_MIN = 10;

// Les commentaires d'un article (spec 025). Le texte est affiché tel quel, jamais interprété : ni HTML, ni
// Markdown, ni lien. Depuis la spec 062, un commentaire paraît dès l'envoi (ADR-0018) ; un collaborateur qui a le
// droit « Modération : Supprimer » le retire après coup. L'API décide du périmètre : hors du sien, 404.
export function Commentaires({ adresse }: { adresse: string }) {
  const [page, setPage] = useState(1);
  const { data: moi } = useMoi();
  // Spec 065 : un visiteur confirmé commente aussi, sans points ni club.
  const peutCommenter =
    moi?.role === "eleve" || moi?.role === "encadreur" || moi?.role === "visiteur";
  const publics = useQuery({
    queryKey: ["commentaires", adresse, page],
    queryFn: () => chargerCommentaires(adresse, page),
  });
  const miens = useQuery({
    queryKey: ["mes-commentaires", adresse],
    queryFn: () => chargerMesCommentaires(adresse),
    enabled: peutCommenter,
  });
  // Les commentaires envoyés avant la spec 062 peuvent encore attendre une décision.
  const enAttente = (miens.data?.commentaires ?? []).filter((c) => c.etat === "en_attente");
  const admin = useQuery({
    queryKey: ["admin-moi"],
    queryFn: chargerAdminMoi,
    enabled: moi?.role === "admin",
    retry: false,
  });
  const peutRetirer = admin.data ? peut(admin.data, "moderation", "depublier") : false;
  const [aRetirer, setARetirer] = useState<string | null>(null);
  // Un encadreur pas encore vérifié : l'API refuse, on le lui explique au lieu d'un formulaire qui échouerait.
  const refus =
    miens.error instanceof ErreurApi && miens.error.statut === 403 ? miens.error.message : null;
  const total = publics.data?.total ?? 0;

  return (
    <section aria-labelledby="commentaires" className="mt-14 border-t pt-10">
      <h2 id="commentaires" className="flex items-center gap-2 text-2xl text-logo-blue">
        <MessageCircle className="size-6" />
        {m.commentaires_titre()}
        {total > 0 && <span className="text-base text-muted-foreground">({total})</span>}
      </h2>

      {publics.isError ? (
        <p className="mt-4 text-sm text-muted-foreground">{m.commentaires_indisponibles()}</p>
      ) : publics.isPending ? (
        <Loader2
          className="mt-4 size-5 animate-spin text-muted-foreground"
          aria-label={m.commun_chargement()}
        />
      ) : total === 0 ? (
        <p className="mt-4 text-sm text-muted-foreground">{m.commentaires_aucun()}</p>
      ) : (
        <ol className="mt-6 space-y-4">
          {publics.data.commentaires.map((c) => (
            <li key={c.id} className="rounded-2xl bg-white p-4 shadow-sm">
              <p className="text-sm">
                <strong className="text-ink">{signer(c.signature)}</strong>
                <span className="text-muted-foreground"> · {dateCourte(c.publie_le)}</span>
              </p>
              <p className="mt-2 whitespace-pre-line break-words text-ink/90">{c.texte}</p>
              {peutRetirer && (
                <Button
                  variant="ghost"
                  size="sm"
                  className="mt-2 rounded-full text-destructive"
                  aria-label={`Retirer le commentaire de ${signer(c.signature)}`}
                  onClick={() => setARetirer(c.id)}
                >
                  <Trash2 className="size-4" /> Retirer
                </Button>
              )}
            </li>
          ))}
        </ol>
      )}
      {publics.data && publics.data.pages > 1 && (
        <nav aria-label={m.commentaires_pages()} className="mt-4 flex items-center gap-3 text-sm">
          <Button
            variant="outline"
            size="sm"
            disabled={page <= 1}
            onClick={() => setPage(page - 1)}
          >
            {m.classement_precedents()}
          </Button>
          <span>
            {m.articles_page_sur({ page: String(page), pages: String(publics.data.pages) })}
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={page >= publics.data.pages}
            onClick={() => setPage(page + 1)}
          >
            {m.classement_suivants()}
          </Button>
        </nav>
      )}

      {enAttente.length > 0 && (
        <div className="mt-6 space-y-3">
          {enAttente.map((c) => (
            <div key={c.id} className="rounded-2xl border border-dashed bg-sun/10 p-4">
              <p className="text-xs font-bold text-ink/70">
                Ton commentaire · en attente de validation
              </p>
              <p className="mt-2 whitespace-pre-line break-words text-ink/80">{c.texte}</p>
            </div>
          ))}
        </div>
      )}

      {peutCommenter && refus ? (
        <p className="mt-6 rounded-2xl bg-mist p-4 text-sm">{refus}</p>
      ) : peutCommenter ? (
        <Formulaire adresse={adresse} eleve={moi.role === "eleve"} />
      ) : moi ? null : (
        <p className="mt-6 rounded-2xl bg-mist p-4 text-sm">
          <Link to="/connexion" className="font-bold text-logo-blue hover:underline">
            {m.commentaires_connecte_toi()}
          </Link>
          {m.commentaires_pour_commenter()}
        </p>
      )}
      {peutRetirer && (
        <Retrait adresse={adresse} commentaireId={aRetirer} onFermer={() => setARetirer(null)} />
      )}
    </section>
  );
}

// Le retrait par l'équipe : un motif lu par l'auteur, gardé dans l'historique ; le commentaire reste en base.
function Retrait({
  adresse,
  commentaireId,
  onFermer,
}: {
  adresse: string;
  commentaireId: string | null;
  onFermer: () => void;
}) {
  const client = useQueryClient();
  const [motif, setMotif] = useState("");
  // Une seule sortie, qui remet tout à zéro : rouvert sur un autre commentaire, le dialogue repart vide.
  const fermer = () => {
    setMotif("");
    retrait.reset();
    onFermer();
  };
  const recharger = () => void client.invalidateQueries({ queryKey: ["commentaires", adresse] });
  const retrait = useMutation({
    mutationFn: (id: string) => retirerCommentaireEquipe(id, motif.trim()),
    onSuccess: () => {
      fermer();
      recharger();
    },
    // Déjà retiré par quelqu'un d'autre, ou hors du périmètre : la liste se met à jour derrière le message.
    onError: (e) => {
      if (e instanceof ErreurApi && (e.statut === 404 || e.statut === 409)) recharger();
    },
  });
  // L'API ne dit pas d'où vient un commentaire : un collaborateur de DRE voit le bouton partout, et l'API répond 404
  // hors de son périmètre (spec 062).
  const erreur = retrait.error
    ? retrait.error instanceof ErreurApi && retrait.error.statut === 404
      ? "Ce commentaire n'est plus en ligne, ou il n'est pas dans ton périmètre."
      : retrait.error instanceof ErreurApi
        ? retrait.error.message
        : m.erreur_indisponible()
    : null;

  return (
    <Dialog
      open={commentaireId !== null}
      onOpenChange={(ouvert) => {
        if (!ouvert) fermer();
      }}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Retirer ce commentaire</DialogTitle>
          <DialogDescription>
            Il disparaît du site mais reste dans l'historique. Son auteur est prévenu et lit le
            motif.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-2">
          <Label htmlFor="motif-retrait-commentaire">Motif</Label>
          <Textarea
            id="motif-retrait-commentaire"
            value={motif}
            rows={3}
            maxLength={2000}
            onChange={(e) => setMotif(e.target.value)}
          />
          <p className="text-xs text-muted-foreground">Au moins {MOTIF_MIN} caractères.</p>
        </div>
        {erreur && (
          <Alert variant="destructive">
            <AlertDescription>{erreur}</AlertDescription>
          </Alert>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" className="rounded-full" onClick={fermer}>
            Annuler
          </Button>
          <Button
            variant="destructive"
            className="rounded-full"
            disabled={retrait.isPending || motif.trim().length < MOTIF_MIN || !commentaireId}
            onClick={() => commentaireId && retrait.mutate(commentaireId)}
          >
            {retrait.isPending && <Loader2 className="size-4 animate-spin" />} Retirer du site
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

function Formulaire({ adresse, eleve }: { adresse: string; eleve: boolean }) {
  const client = useQueryClient();
  const [texte, setTexte] = useState("");
  const [afficherClub, setAfficherClub] = useState(true);
  const [confirmation, setConfirmation] = useState(false);
  const envoi = useMutation({
    mutationFn: () => commenterArticle(adresse, texte, eleve && afficherClub),
    onSuccess: () => {
      setTexte("");
      setConfirmation(true);
      void client.invalidateQueries({ queryKey: ["mes-commentaires"] });
      void client.invalidateQueries({ queryKey: ["commentaires", adresse] });
    },
  });
  const vide = texte.trim().length === 0;
  const erreur = envoi.error
    ? envoi.error instanceof ErreurApi
      ? envoi.error.message
      : m.erreur_indisponible()
    : null;

  return (
    <form
      className="mt-6 space-y-3 rounded-2xl bg-white p-4 shadow-sm"
      onSubmit={(e) => {
        e.preventDefault();
        if (!vide && !envoi.isPending) envoi.mutate();
      }}
    >
      <Label htmlFor="commentaire">Ton commentaire</Label>
      <Textarea
        id="commentaire"
        value={texte}
        maxLength={LONGUEUR_MAX}
        rows={4}
        onChange={(e) => {
          setTexte(e.target.value);
          setConfirmation(false);
        }}
        placeholder="Partage ton avis ou ton expérience, avec respect."
      />
      {eleve && (
        <label className="flex items-center gap-3 text-sm">
          <Checkbox checked={afficherClub} onCheckedChange={(v) => setAfficherClub(v === true)} />
          Afficher mon club à côté de mon pseudonyme
        </label>
      )}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="text-xs text-muted-foreground">
          {texte.length} / {LONGUEUR_MAX} · publié aussitôt, sans numéro, e-mail ni lien
        </span>
        <Button type="submit" className="rounded-full font-bold" disabled={vide || envoi.isPending}>
          {envoi.isPending ? (
            <Loader2 className="size-4 animate-spin" />
          ) : (
            <Send className="size-4" />
          )}
          Envoyer
        </Button>
      </div>
      {confirmation && (
        <p role="status" className="text-sm font-semibold text-ink">
          {CONFIRMATION}
        </p>
      )}
      {erreur && (
        <Alert variant="destructive">
          <AlertDescription>{erreur}</AlertDescription>
        </Alert>
      )}
    </form>
  );
}
