# 055 — Mot de passe des collaborateurs

## Objectif

Un collaborateur qui oublie son mot de passe reste dehors : le lien « mot de passe oublié » lui est refusé (spec 039),
et aucun écran ne permet à l'équipe de l'aider. La spec 039 renvoyait à une « réinitialisation par le
super-administrateur » qui n'a pas été construite. Autre manque : un collaborateur connecté ne peut pas changer son
propre mot de passe, car l'écran n'existe que dans les espaces élève et encadreur. Trouvé en écrivant le guide du
super-administrateur (2026-11-30).

## Comportement attendu

### 1. Un super-administrateur envoie un lien à un collaborateur

1. Sur la fiche d'un collaborateur actif, un bouton **Envoyer un lien de mot de passe**.
2. Le super-administrateur saisit un motif et confirme.
3. Le collaborateur reçoit un e-mail avec un lien valable **30 minutes**, à usage unique. Un lien plus récent annule
   le précédent. Son mot de passe actuel marche encore jusqu'au choix du nouveau.
4. Il choisit son mot de passe ; toutes ses sessions sont coupées. À la connexion, le code de la **double
   authentification reste exigé** : le lien seul n'ouvre rien.
5. Le super-administrateur ne voit ni le lien, ni le mot de passe.

### 2. Un collaborateur change son propre mot de passe

Dans l'espace admin, la page « Double authentification » devient **Sécurité du compte** et propose aussi de changer
son mot de passe (actuel, nouveau). Ses autres sessions sont coupées ; celle en cours reste ouverte.

## Critères d'acceptation

- [x] Étant donné un super-administrateur et un collaborateur actif, quand il envoie le lien avec un motif, alors un
      e-mail part à l'adresse du collaborateur et l'envoi est au journal (auteur, cible, motif), sans lien ni jeton.
- [x] Le lien permet de choisir un mot de passe une fois, pendant 30 minutes ; ensuite l'ancien mot de passe ne marche
      plus, les sessions sont coupées et la connexion demande toujours le code.
- [x] Un collaborateur qui n'est pas super-administrateur reçoit 403 ; un super-administrateur ne peut pas viser son
      propre compte.
- [x] Un collaborateur invité, suspendu, révoqué ou dont l'accès a pris fin : refus, aucun e-mail.
- [x] La demande publique « mot de passe oublié » reste refusée à un collaborateur, avec la même réponse que pour un
      compte inconnu.
- [x] Un collaborateur change son mot de passe avec l'actuel ; un actuel faux est refusé et compte dans la limite
      d'essais.
- [x] Les deux écrans sont utilisables à 375 px et au clavier.

## Cas limites et erreurs

- **E-mail qui ne part pas** : le super-administrateur est prévenu et peut réessayer ; rien n'a changé pour le compte.
- **Compte suspendu ou accès terminé entre l'envoi et l'ouverture du lien** : lien invalide.
- **Deux envois rapprochés** : seul le dernier lien marche.
- **Maintenance active** : choisir un nouveau mot de passe suit la règle de la spec 047.
- **Compte suspendu puis réactivé** : un lien reçu avant la suspension ne revit pas, car suspendre est la réponse à une
  messagerie compromise.
- **Étape « code » ouverte avec l'ancien mot de passe** : elle tombe avec les sessions.
- **Adresse e-mail perdue ou compromise** : le lien ne suffit pas sans la double authentification. Le
  super-administrateur suspend le compte ; changer l'adresse d'un collaborateur reste hors périmètre.
- **Collaborateur sans droit sensible, donc peut-être sans double authentification** : le lien suffit alors, comme
  pour un encadreur.
- **Dernier super-administrateur qui oublie son mot de passe** : l'équipe technique, comme aujourd'hui. Le guide
  conseille deux super-administrateurs.

## Hors périmètre

- Mot de passe provisoire affiché au super-administrateur : il permettrait de se connecter à la place du collaborateur.
- « Mot de passe oublié » en libre-service pour les collaborateurs.
- Changer l'adresse e-mail d'un collaborateur.

## Questions ouvertes

Aucune. Validé le 2026-11-30 : le lien par e-mail, et la page « Sécurité du compte » dans cette spec.
