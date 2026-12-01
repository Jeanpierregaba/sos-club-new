# 057 — Certification réservée aux élèves

**Statut : validée le 2026-12-01.**

Sources : demande du 2026-12-01 ; amende la [spec 029](../029-certification/spec.md) et le PRD
(« Quiz et certification », barème des encadreurs), ainsi que le cahier des charges encadreur (§ 3, 6 et 10).

Décisions du porteur du projet (2026-12-01) :

- seuls les élèves passent la certification Génie Imhotep ;
- un encadreur garde les quiz « jeux », sans points, comme aujourd'hui ;
- les certificats déjà obtenus par des encadreurs sont **révoqués** et leurs points **retirés** ; leurs badges ne
  s'affichent plus.

## Objectif

Aujourd'hui, un encadreur vérifié ouvre le parcours, gagne badges, certificat et +1 000 points. La plateforme doit
appliquer la règle : la certification est le parcours des élèves ; l'encadreur les y accompagne.

## Comportement attendu

1. **Parcours.** Pour un encadreur, `/certification/parcours` et ses quiz renvoient à une page qui explique que la
   certification est réservée aux élèves, avec un lien vers les quiz. L'API refuse (403) le parcours, le lancement, la
   reprise et la réponse à un quiz de certification, quel que soit l'état de son compte.
2. **Quiz des jeux.** Rien ne change pour lui : mêmes quiz, mêmes vies, sans points.
3. **Parties en cours.** Les parties de certification commencées par un encadreur sont closes sans réussite.
4. **Acquis.** Chaque certificat valide d'un encadreur est révoqué avec le motif « La certification Génie Imhotep est
   désormais réservée aux élèves. » Sa page de vérification affiche « révoqué », son PDF n'est plus servi. Les points
   du certificat sont retirés par une ligne opposée, dans le semestre d'origine. La personne reçoit une notification
   avec ce motif. Ses badges ne s'affichent plus, dans son espace comme dans l'espace admin. Rien n'est effacé : ses
   anciennes notifications (« Badge obtenu ») restent dans son historique.
5. **Barème.** La ligne « Certification Génie Imhotep » de l'encadreur est désactivée et n'est plus « en service ».
6. **Espace admin.** Le suivi de la certification ne compte et ne liste que des élèves, export CSV compris. Les
   certificats révoqués d'encadreurs restent dans la liste des certificats, pour mémoire ; leur réémission est refusée.
7. **Textes.** L'inscription d'un encadreur, les pages publiques et les messages ne lui promettent plus la
   certification, en français, anglais et allemand.

## Critères d'acceptation

- [x] Étant donné un encadreur vérifié, quand il appelle le parcours, lance, reprend ou répond à un quiz de
      certification, alors l'API répond 403 et rien n'est écrit.
- [x] Le même encadreur liste et joue les quiz des jeux ; un encadreur non vérifié reste refusé.
- [x] Un élève confirmé joue la certification, gagne badges, certificat et points exactement comme avant.
- [x] Après la migration, aucun certificat d'encadreur n'est valide, la vérification publique affiche « révoqué » et
      `certificat.pdf` répond 404 au titulaire.
- [x] Les +1 000 points sont retirés une seule fois, dans le semestre d'origine ; relancer la migration ne change rien.
      Les autres points de l'encadreur ne bougent pas.
- [x] Un certificat d'encadreur déjà révoqué avant la migration garde son motif et n'est pas débité deux fois.
- [x] Aucune partie de certification d'un encadreur ne reste « en cours » (elle bloquerait une vie).
- [x] Aucun écran ni aucune réponse de l'API ne montre de badge à un encadreur ou sur sa fiche (hors notifications
      passées).
- [x] Le suivi admin et son CSV ne contiennent aucun encadreur ; la réémission d'un certificat d'encadreur est refusée.
- [x] Les trois langues ne promettent plus la certification aux encadreurs.

## Cas limites et erreurs

- **Semestre clôturé.** Le palmarès publié ne change pas : le retrait s'inscrit au registre, comme toute annulation.
- **Encadreur passant de 0 à un total négatif** : impossible, le gain retiré est toujours inclus dans le total.
- **Partie ouverte pendant le déploiement** : la réponse suivante reçoit 403 et la page explique pourquoi.
- **Un élève devenu encadreur** : aucun cas, un compte ne change pas de rôle.
- **Retour arrière de la migration** : il rouvre la ligne du barème mais ne rétablit ni certificats ni points ; il le
  dit clairement. Les écritures du registre ne s'effacent pas.

## Hors périmètre

- Les points des quiz des jeux pour les encadreurs (0, inchangé).
- « Élève accompagné jusqu'à la certification » (+50, pas en service).

## Questions ouvertes

Aucune.
