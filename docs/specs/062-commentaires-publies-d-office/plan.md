# 062 — Plan

## API

**Publication d'office** (`backend/app/moderation/decisions.py`, `backend/app/commentaires/service.py`)
- `mettre_en_ligne` et `_consigner` prennent le décideur (`Utilisateur | None`) au lieu d'un `Acces` : les appelants
  actuels passent `acces.utilisateur`. Pour un commentaire, aucun décideur : la décision « approuver » est écrite
  avec `decide_par` nul (« Publié d'office » dans l'historique), les points sans `valide_par`, le journal au nom de
  l'auteur (`commentaire_publie_d_office`), et l'auteur n'est pas notifié (`avis=False`). Le rédacteur de l'article l'est
  toujours (`a_la_publication`).
- `commentaires.envoyer` : `forums.contact.refuser_les_coordonnees(texte)` avant toute écriture, puis `moteur.creer`,
  `moteur.soumettre` (garde le contrôle du compte et de l'encadreur vérifié), puis `mettre_en_ligne`, dans la même
  transaction. Les commentaires déjà en attente restent dans la file.
- `ReponseEnvoi` (ou équivalent) : l'état renvoyé devient `publie`.

**Retrait par l'équipe** (`router_admin` dans `backend/app/commentaires/router.py`)
- `POST /api/admin/commentaires/{id}/retirer` `{motif}` : `exiger_permission("moderation", Action.depublier)`.
  Service : contenu verrouillé ; pas un commentaire → 404 ; hors DRE → 404 ; motif < `motif_min` (passé à 10 pour
  le type commentaire) → 422 ; pas en ligne → 409 ; sinon `retirer_du_site` (décision, notification avec motif,
  journal `commentaire_depublie`, rien n'est effacé).
- `openapi.json` et `schema.gen.ts` régénérés.

## Site

- `src/components/articles/Commentaires.tsx` : message « Ton commentaire est publié. » et rafraîchissement de la liste
  publique après l'envoi ; le bloc « en attente » reste pour les anciens commentaires. Erreur 422 du filtre affichée
  telle quelle (déjà traduite par `ErreurApi`).
- Bouton « Retirer » sous chaque commentaire si `useAdminMoi` (ou l'équivalent existant) donne
  `peut(admin, "moderation", "depublier")` ; boîte de dialogue avec motif (10 caractères au moins), puis
  rafraîchissement. Textes de l'espace connecté en français (pas dans les messages traduits) sauf ce que voit le
  public.
- `src/routes/index.tsx` + `src/lib/magazine.ts` : `dispositionSuivants(n)` → `"aucun" | "cartes" | "carrousel"` ;
  cartes fixes (même visuel que les cartes du carrousel, sans animation) pour 1 ou 2.
- `messages/*.json` : nouvelle confirmation si elle est sur une page traduite.

## Docs
- ADR-0018 ; SECURITY.md (ligne des commentaires) ; AGENTS.md (règle non négociable : exception des commentaires).

## Tests
- API : publication d'office (élève, encadreur), filtre (4 sortes de coordonnées), points et plafond, notification
  du rédacteur, hors file, retrait (droit, DRE, motif, 409, 404, notification, journal, conservation), compte
  suspendu.
- Site : `dispositionSuivants`, bouton « Retirer » visible ou non, confirmation après envoi.
