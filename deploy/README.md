# Déploiement sur le VPS

Un seul VPS héberge la preprod et la prod, derrière un même proxy HTTPS. La décision est expliquée dans
[l'ADR 0007](../docs/decisions/0007-deploiement-vps-docker-compose.md).

| Branche   | Environnement | Accès              |
| --------- | ------------- | ------------------ |
| `develop` | preprod       | Public, non indexé |
| `main`    | prod          | Public             |

À chaque push, GitHub Actions vérifie le code, construit les images, les publie sur GitHub Container Registry,
puis lance `deployer.sh` sur le VPS : sauvegarde, migrations, nouveaux conteneurs, et retour automatique à la
version précédente s'ils ne démarrent pas. Après les migrations, le même service charge la banque du défi du jour
(`python -m app.jeux.banque_initiale`) : il n'ajoute que les questions absentes, actives en preprod et désactivées en
prod tant que l'équipe nationale ne les a pas relues. Il publie ensuite les livres officiels de la bibliothèque
(`python -m app.bibliotheque.livres_officiels`, spec 050), une seule fois chacun. S'ils échouent, le déploiement
continue et le journal affiche « Livres non chargés » ; une fois la cause réglée, relance depuis le dossier de
l'environnement : `docker compose --profile migrations run --rm -T migrations` (il ne refait que ce qui manque).
**Un push sur `main` part en production sans validation
supplémentaire** : sur un dépôt privé en GitHub Free, les approbations de déploiement ne sont pas disponibles.

## Avant la production

- **Données d'élèves** : aucune donnée réelle avant le récépissé de l'IPDCP (`docs/PRD.md`, Q8 et Q9).
- **VPS hors du Togo** : c'est un transfert vers un pays tiers, à signaler d'abord à l'IPDCP (loi n° 2019-014, art. 28).
- **Sauvegardes** : elles restent sur le VPS tant que l'étape 8 n'est pas faite. Si le VPS disparaît, elles disparaissent avec lui.

## Mise en place, une seule fois

Prérequis : un VPS Linux Debian ou Ubuntu en x86-64, et deux noms de domaine pointant vers lui. Prévois au moins
2 vCPU et 4 Go de mémoire : c'est une estimation, à mesurer sous charge.

**1. Préparer le serveur**, en root. Installe Docker depuis la
[documentation officielle](https://docs.docker.com/engine/install/), puis :

```bash
adduser --disabled-password --gecos "" deploiement
```

```bash
usermod -aG docker deploiement
```

```bash
install -d -o deploiement -g deploiement -m 750 /opt/sosclub /opt/sosclub/preprod /opt/sosclub/prod /opt/sosclub/proxy
```

```bash
apt install -y ufw && ufw allow OpenSSH && ufw allow 80,443/tcp && ufw allow 443/udp && ufw enable
```

Si SSH n'écoute pas sur le port 22, remplace `OpenSSH` par ton port, sinon tu te bloques dehors.

Le groupe `docker` donne des droits équivalents à root : la clé de déploiement est donc une clé sensible.
Désactive aussi la connexion SSH par mot de passe.

**2. Créer la clé de déploiement**, sur ton ordinateur :

```bash
ssh-keygen -t ed25519 -f ~/.ssh/sosclub_deploiement -C "github-actions-sosclub" -N ""
```

Copie le contenu de `~/.ssh/sosclub_deploiement.pub`, puis, sur le VPS, en root, colle-le à la place de `CLE_PUBLIQUE` :

```bash
install -d -m 700 -o deploiement -g deploiement /home/deploiement/.ssh
```

```bash
echo "CLE_PUBLIQUE" >> /home/deploiement/.ssh/authorized_keys && chown deploiement:deploiement /home/deploiement/.ssh/authorized_keys && chmod 600 /home/deploiement/.ssh/authorized_keys
```

**3. Lancer le proxy**, sur le VPS, avec l'utilisateur `deploiement`. Copie-y `deploy/proxy/compose.yaml` et
`deploy/proxy/Caddyfile` dans `/opt/sosclub/proxy/`, puis crée `/opt/sosclub/proxy/.env` à partir de
`deploy/proxy/env.example` :

```bash
docker network create web-prod && docker network create web-preprod
```

```bash
cd /opt/sosclub/proxy && chmod 600 .env && docker compose up -d --wait
```

**4. Configurer chaque environnement** : crée `/opt/sosclub/preprod/.env` et `/opt/sosclub/prod/.env` à partir de
`deploy/env.example`, avec un mot de passe différent pour chacun, en droits `600`.

**5. Déclarer les secrets sur GitHub**, depuis ton ordinateur :

```bash
gh secret set VPS_HOTE --body "adresse-du-vps"
```

```bash
gh secret set VPS_UTILISATEUR --body "deploiement"
```

```bash
gh secret set VPS_SSH_KEY < ~/.ssh/sosclub_deploiement
```

```bash
ssh-keyscan -t ed25519 -p 22 adresse-du-vps | gh secret set VPS_KNOWN_HOSTS
```

Si SSH écoute sur un autre port, indique-le dans `-p` ci-dessus et déclare-le aussi :

```bash
gh secret set VPS_PORT --body "2222"
```

Vérifie que l'empreinte obtenue par `ssh-keyscan` est bien celle du serveur, indiquée par ton hébergeur ou par
`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` sur le VPS.

**6. Activer le déploiement.** Tant que cette variable n'existe pas, les pushs lancent seulement les vérifications :

```bash
gh variable set DEPLOIEMENT_ACTIF --body "true"
```

Le prochain push sur `develop` déploie la preprod, le prochain push sur `main` déploie la prod.

**7. Créer le premier admin** de chaque environnement, sur le VPS, une fois celui-ci déployé. Pour la preprod,
remplace `prod` par `preprod` :

```bash
cd /opt/sosclub/prod && docker compose exec -it api python -m app.comptes.creer_compte --role admin --identifiant ton-identifiant --prenom Prénom --nom Nom --email adresse@exemple.tg
```

**Comptes de test de la preprod** (facultatif) : un super-administrateur (2FA active), un encadrant actif, un
élève et un élève président d'un club actif, tous du même établissement de la DRE Grand Lomé. Le script est
refusé hors de la preprod. Relancé, il change les mots de passe et coupe les sessions en cours.

```bash
cd /opt/sosclub/preprod && docker compose exec -T api python -m app.seed_preprod
docker compose exec -T api cat /tmp/comptes-preprod.txt
```

Le fichier d'accès est dans le `/tmp` du conteneur, effacé au prochain déploiement : copie les accès dans un
gestionnaire de mots de passe, efface le terminal (`clear`), puis supprime le fichier
(`docker compose exec -T api rm /tmp/comptes-preprod.txt`). Le script refuse de tourner si l'établissement de
test a déjà un autre club actif, ou si une passation du club de test est en attente : il dit quoi faire.

**8. Programmer les sauvegardes**, sur le VPS, avec `crontab -e` (chaque nuit à 2 h et 3 h, heure du serveur) :

```cron
0 2 * * * /opt/sosclub/prod/sauvegarder.sh >> /opt/sosclub/prod/sauvegardes.log 2>&1
0 3 * * * /opt/sosclub/preprod/sauvegarder.sh >> /opt/sosclub/preprod/sauvegardes.log 2>&1
```

Il reste à copier `/opt/sosclub/prod/sauvegardes/` hors du VPS, de façon chiffrée. Le service reste à choisir.

**8 bis. Programmer les échéances des clubs** (spec 033), dans le même `crontab -e`, chaque matin à 6 h : un club
passé sous le seuil de 3 encadrants et 21 élèves est suspendu au bout de 15 jours, et ses encadrants reçoivent un
rappel à J+7 et J+14. Sans cette ligne, l'affichage reste juste, mais les rappels ne partent pas.

```cron
0 6 * * * cd /opt/sosclub/prod && docker compose exec -T api python -m app.clubs.echeances >> /opt/sosclub/prod/echeances.log 2>&1
5 6 * * * cd /opt/sosclub/preprod && docker compose exec -T api python -m app.clubs.echeances >> /opt/sosclub/preprod/echeances.log 2>&1
```

**8 ter. Programmer les rappels de l'agenda** (spec 041), dans le même `crontab -e`, chaque matin à 7 h : les
membres qui participent à un événement du lendemain reçoivent un rappel sur le site. Relancer la commande n'envoie
rien de plus.

```cron
0 7 * * * cd /opt/sosclub/prod && docker compose exec -T api python -m app.agenda.rappels >> /opt/sosclub/prod/rappels.log 2>&1
5 7 * * * cd /opt/sosclub/preprod && docker compose exec -T api python -m app.agenda.rappels >> /opt/sosclub/preprod/rappels.log 2>&1
```

**8 quater. Programmer l'effacement des comptes** (spec 063), dans le même `crontab -e`, chaque nuit à 4 h : les
comptes dont la suppression a été demandée il y a 30 jours sont effacés. Sans cette ligne, ils restent masqués mais
ne sont jamais effacés ; l'équipe peut toujours effacer un compte depuis sa fiche. Relancer la commande n'efface
rien de plus.

```cron
0 4 * * * cd /opt/sosclub/prod && docker compose exec -T api python -m app.comptes.effacement >> /opt/sosclub/prod/effacement.log 2>&1
5 4 * * * cd /opt/sosclub/preprod && docker compose exec -T api python -m app.comptes.effacement >> /opt/sosclub/preprod/effacement.log 2>&1
```

**8 quinquies. Classement et validations** (spec 079) : rien à ajouter à la crontab. L'API vérifie elle-même les
places du classement toutes les 15 minutes ; si la vérification s'arrête plus d'une heure, le module « Classement » et
le tableau de bord l'affichent. Après le déploiement de la spec 079 :

- attribue « Suppressions de compte : approuver » et « Retraits et changements d'établissement : approuver » aux collaborateurs qui valideront ces demandes
  (sinon, seuls les super-administrateurs les voient) ;
- préviens les collaborateurs qui avaient « Points et classements : modifier » : la migration le leur retire, les corrections de
  points passent désormais par un super-administrateur.

**9. Brancher l'envoi des e-mails** (spec 030). Sans SMTP, la production refuse l'inscription des visiteurs (leur
code de confirmation ne pourrait pas partir) et n'envoie ni invitation ni avis aux encadrants. Fournisseur proposé :
[Brevo](https://www.brevo.com/), offre gratuite (environ 300 e-mails par jour : vérifie sur sa page tarifs).

1. Crée le compte Brevo de l'association, puis ajoute et **authentifie le domaine d'envoi** : Brevo donne les
   enregistrements DNS (SPF, DKIM et DMARC) à créer chez ton registraire. Sans eux, les codes arrivent en
   courriers indésirables.
2. Dans Brevo, « SMTP & API » : génère une **clé SMTP** (pas une clé d'API). Note l'hôte, le port et l'identifiant
   affichés.
3. Dans le fichier d'environnement de la préproduction, puis dans celui de la production (étape 4), renseigne
   `SMTP_HOTE`, `SMTP_PORT` (587), `SMTP_SECURITE` (`starttls`), `SMTP_UTILISATEUR`, `SMTP_MOT_DE_PASSE` (la clé
   SMTP) et `SMTP_EXPEDITEUR`, par exemple `Clubs Santé SOS Docteur TV <no-reply@ton-domaine.tg>`, sur le domaine
   authentifié.
4. Relance l'API (`docker compose up -d`), puis inscris un visiteur de test en préproduction : le code doit arriver
   en boîte de réception. Le logo des e-mails est servi par le site (`/logo-email.png`).

Ces accès ne vont jamais dans le dépôt.

## Au quotidien

**Revenir à une version précédente** : dans l'onglet Actions de GitHub, lance « Déploiement » à la main, avec
l'environnement et le SHA complet d'un commit déjà déployé. Ou en ligne de commande :

```bash
gh workflow run deployer.yml --ref main -f environnement=prod -f version=SHA_COMPLET
```

Le bouton n'apparaît dans l'onglet Actions qu'une fois `deployer.yml` présent sur `main`. Un retour arrière ne lance
pas les migrations : le code revient en arrière, **pas la base**. Chaque migration doit donc rester compatible avec
la version précédente de l'API.

À la main sur le VPS, sans jeton de registre (les images doivent déjà être sur le serveur) :

```bash
/opt/sosclub/prod/deployer.sh prod SHA_COMPLET --retour-arriere < /dev/null
```

**Retirer les données de test de la production** (spec 070) : si des comptes de `app.seed_preprod`
(`preprod.*` et leurs figurants `figurant.preprod.*`) se trouvent dans la base de production, par exemple après une
copie de la préproduction, la commande `app.retirer_donnees_de_test` les retire.

Elle annule leurs points par des lignes négatives et efface les comptes d'élèves et d'encadrants, comme le fait
l'équipe. Elle révoque le compte de l'équipe de test. Elle rend au club de test son nom par défaut et, s'il ne lui
reste aucun vrai membre, l'état « en constitution ». Il faut qu'un vrai super-administrateur actif existe : sinon,
elle refuse.

1. Sauvegarde la base :

```bash
cd /opt/sosclub/prod && ./sauvegarder.sh avant-retrait-test
```

2. Étape à blanc, qui n'écrit rien. Relis la liste des comptes : chaque identifiant doit commencer par `preprod.` ou
   `figurant.preprod.`.

```bash
docker compose exec -T api python -m app.retirer_donnees_de_test
```

3. Retrait, en une transaction :

```bash
docker compose exec -T api python -m app.retirer_donnees_de_test --appliquer
```

L'étape à blanc signale aussi un « Semestre de démonstration » créé par le seed, s'il y en a un : la commande n'y
touche pas, vérifie-le dans l'admin. Un classement déjà clôturé (année ou semestre) reste figé et garde ces
comptes, sous le nom « Ancien membre ».

4. Vérifie la carte des clubs et le podium sur le site. Relancée, la commande doit répondre « Aucune donnée de test
   trouvée ». Les contenus publiés par ces comptes restent en ligne, signés « Ancien membre ». La commande les
   compte ; retire-les depuis la modération si besoin.

**Restaurer une sauvegarde** : cela efface la base actuelle. Fais d'abord une sauvegarde de l'état actuel, arrête
l'API, recrée une base vide, puis restaure en une seule transaction, qui s'arrête à la première erreur :

```bash
cd /opt/sosclub/prod && ./sauvegarder.sh avant-restauration && docker compose stop api site
```

```bash
docker compose exec -T db dropdb --username sosclub --force sosclub && docker compose exec -T db createdb --username sosclub sosclub
```

```bash
docker compose exec -T db pg_restore --username sosclub --dbname sosclub --single-transaction --exit-on-error < sauvegardes/FICHIER.dump
```

Restaure aussi les fichiers (photos des articles) de la même sauvegarde, API arrêtée. Les fichiers plus récents
que la sauvegarde restent sur le volume sans être référencés : ils sont sans effet.

```bash
docker compose run --rm --no-deps -T --entrypoint tar api -C /donnees/fichiers -xzf - < sauvegardes/FICHIER-fichiers.tar.gz
```

Redéploie ensuite, en retour arrière, **la version qui tournait quand la sauvegarde a été faite** : son nom de
fichier l'indique (`depuis-SHA`). Le schéma de la base correspond alors au code.

**Changer de version majeure de PostgreSQL** : ne change jamais `postgres:18-alpine` directement. Une nouvelle
version majeure démarre sur une base vide. Il faut sauvegarder, déployer la nouvelle image sur un nouveau volume,
puis restaurer comme ci-dessus. Dependabot ignore donc ces montées de version.

**Modifier le proxy** : le CI/CD ne le met pas à jour, car il est partagé par les deux environnements. Après un
changement de `deploy/proxy/`, copie les fichiers sur le VPS, puis :

```bash
cd /opt/sosclub/proxy && docker compose up -d --wait --force-recreate
```

La recréation coupe les connexions quelques secondes. Elle garantit que Caddy lit le nouveau fichier, ce que ne fait
pas toujours un simple rechargement.

**Rediriger un autre domaine** (par exemple `clubsante.tech` vers la prod) : fais d'abord pointer le domaine vers
l'adresse IP du VPS, puis renseigne `DOMAINES_REDIRIGES` dans `/opt/sosclub/proxy/.env`, séparés par une virgule
(`clubsante.tech, www.clubsante.tech`), et recrée le proxy comme ci-dessus. Caddy obtient leur certificat et répond
par une redirection 301 vers `DOMAINE_PROD`, en gardant le chemin. Ne mets que des domaines qui pointent déjà vers
le VPS : pour les autres, Caddy réessaie sans fin d'obtenir le certificat. Vérifie avec
`curl -sI https://clubsante.tech/bibliotheque`, qui doit renvoyer `301` et `location: https://<domaine de la prod>/bibliotheque`.

**Changer le domaine de la prod** (par exemple de `clubsante.tech` à `clubsante.org`) : trois valeurs changent
ensemble, sinon l'API refuse les formulaires (« Cette action ne peut venir que du site ») ou le site redirige en
boucle.

1. Dans `/opt/sosclub/proxy/.env` : `DOMAINE_PROD` devient le nouveau domaine, et `DOMAINES_REDIRIGES` reçoit
   l'ancien, sans le nouveau (`www.clubsante.org, clubsante.tech, www.clubsante.tech`).
2. Dans `/opt/sosclub/prod/.env` : `SITE_ORIGINE=https://<nouveau domaine>`, sans « / » final.
3. Recrée la prod avec la version en place, puis le proxy :

```bash
cd /opt/sosclub/prod && IMAGE_TAG="$(cat .version)" docker compose up -d --wait --force-recreate api site
```

```bash
cd /opt/sosclub/proxy && docker compose up -d --wait --force-recreate
```

Les sessions ouvertes sur l'ancien domaine sont perdues : chacun se reconnecte une fois. Les anciens liens (e-mails
d'invitation, partages) continuent de marcher par la redirection, chemin et paramètres gardés. Vérifie que
`https://<nouveau domaine>/` répond `200` et que l'ancien répond `301` vers le nouveau.

**Lire les journaux** :

```bash
cd /opt/sosclub/prod && docker compose logs --tail 100 api site
```

## Ce qui a été vérifié, et ce qui ne l'a pas été

Testé en local, avec les vraies images, un registre local et le vrai Caddyfile : déploiement des deux
environnements, accès et en-têtes via le proxy, connexion et rendu serveur en HTTPS,
séparation des bases et des réseaux (la preprod ne joint pas l'API de prod), adresse réseau non falsifiable,
refus d'une origine en http://, sauvegarde et restauration suivant la procédure ci-dessus, retour automatique après
une version cassée, et retour arrière manuel sans migrations.

Si un déploiement échoue au démarrage, les journaux sont écrits dans `/opt/sosclub/<environnement>/echec-<version>.log`
sur le VPS, et non dans GitHub : ils contiennent les adresses des visiteurs.

Pas encore testé : le workflow GitHub de bout en bout, la publication sur GitHub Container Registry, un vrai VPS
et l'obtention de vrais certificats Let's Encrypt. Le premier déploiement sur la preprod servira à le vérifier.
