// Relais local de la suite Playwright (spec 066) : comme Caddy en production, /api va à l'API, le reste au site,
// sur une seule origine (les cookies de session et la vérification d'origine en dépendent).
import http from "node:http";

const port = Number(process.env.E2E_PORT ?? 3030);
const site = Number(process.env.E2E_PORT_SITE ?? port + 1);
const api = Number(process.env.E2E_PORT_API ?? 8031);

http
  .createServer((requete, reponse) => {
    const vers = http.request(
      {
        host: "127.0.0.1",
        port: requete.url?.startsWith("/api") ? api : site,
        path: requete.url,
        method: requete.method,
        headers: requete.headers,
      },
      (r) => {
        reponse.writeHead(r.statusCode ?? 502, r.headers);
        r.pipe(reponse);
      },
    );
    vers.on("error", (erreur) => {
      reponse.writeHead(502);
      reponse.end(String(erreur));
    });
    requete.pipe(vers);
  })
  // Sur la seule boucle locale : le relais n'a rien à faire sur le réseau de la machine.
  .listen(port, "localhost");
