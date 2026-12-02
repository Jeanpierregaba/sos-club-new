import { createFileRoute, Link, notFound } from "@tanstack/react-router";
import { ArrowLeft } from "lucide-react";

import { Commentaires } from "@/components/articles/Commentaires";
import { Couverture, Galerie } from "@/components/articles/Galerie";
import { TexteArticle } from "@/components/articles/TexteArticle";
import { PartagerArticle } from "@/components/partages/PartagerArticle";
import { FilAriane } from "@/components/FilAriane";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import { chargerArticle, ErreurApi } from "@/lib/api/client";
import { signer } from "@/lib/articles";
import { ContenuEnFrancais } from "@/components/ContenuEnFrancais";
import { dateCourte } from "@/lib/dates";
import { m } from "@/paraglide/messages.js";

export const Route = createFileRoute("/articles/$adresse")({
  loader: async ({ params }) => {
    try {
      return await chargerArticle(params.adresse);
    } catch (e) {
      if (e instanceof ErreurApi && e.statut === 404) throw notFound();
      throw e;
    }
  },
  head: ({ loaderData }) => ({
    meta: loaderData
      ? [
          { title: `${loaderData.titre} — Club Santé SOS Docteur TV` },
          { name: "description", content: loaderData.chapo },
          { property: "og:title", content: loaderData.titre },
        ]
      : [{ title: m.article_introuvable_titre() }],
  }),
  errorComponent: ServiceIndisponible,
  notFoundComponent: Introuvable,
  component: Article,
});

function Article() {
  const article = Route.useLoaderData();

  return (
    <div className="min-h-screen overflow-x-clip bg-carnet text-ink">
      <SiteHeader />
      <section className="bg-linear-to-br from-mist via-white to-lilac">
        <div className="mx-auto max-w-3xl px-5 pb-10 pt-8 md:pt-12">
          <FilAriane
            rubrique={m.menu_actualites()}
            parent={{ t: m.menu_magazine(), href: "/magazine" }}
            page={article.titre}
          />
          <Link
            to="/magazine"
            search={{ axe: article.axe.code }}
            hash="articles"
            className="mt-8 inline-block rounded-full bg-white px-3 py-1 text-xs font-bold text-logo-blue shadow-sm"
          >
            {article.axe.libelle}
          </Link>
          {article.nature === "actualite" && (
            <span className="ml-2 mt-8 inline-block rounded-full bg-sun/30 px-3 py-1 text-xs font-bold text-ink">
              {m.articles_actualite_club()}
            </span>
          )}
          <h1 className="mt-4 text-4xl leading-tight text-logo-blue md:text-5xl">
            {article.titre}
          </h1>
          <p className="mt-4 text-lg font-semibold text-ink/75">{article.chapo}</p>
          <ContenuEnFrancais className="mt-4" />
          <p className="mt-5 text-sm text-muted-foreground">
            {m.article_par()} <strong className="text-ink">{signer(article.signature)}</strong> ·{" "}
            {m.article_publie_le({ date: dateCourte(article.publie_le) })}
          </p>
        </div>
      </section>
      <article className="mx-auto max-w-3xl px-5 py-10">
        {article.couverture && (
          <figure className="mb-8">
            <Couverture
              adresse={article.adresse}
              photo={article.couverture}
              className="rounded-3xl shadow-card"
            />
            {article.couverture.legende && (
              <figcaption className="mt-2 text-sm text-muted-foreground">
                {article.couverture.legende}
              </figcaption>
            )}
          </figure>
        )}
        <TexteArticle texte={article.texte} />
        <Galerie adresse={article.adresse} photos={article.photos} />
        {/* Le partage vérifié (spec 044) et les commentaires portent sur les articles personnels et ceux de l'équipe (spec 061), pas sur les
            actualités d'un club. */}
        {article.nature !== "actualite" && (
          <PartagerArticle adresse={article.adresse} titre={article.titre} />
        )}
        {article.nature !== "actualite" && <Commentaires adresse={article.adresse} />}
        <Link
          to="/magazine"
          className="mt-12 inline-flex items-center gap-2 font-bold text-logo-blue hover:underline"
        >
          <ArrowLeft className="size-4" /> {m.article_tous()}
        </Link>
      </article>
      <SiteFooter />
    </div>
  );
}

function Introuvable() {
  return (
    <div className="min-h-screen bg-carnet text-ink">
      <SiteHeader />
      <main className="mx-auto max-w-xl px-5 py-24 text-center">
        <h1 className="text-4xl text-logo-blue">{m.article_introuvable()}</h1>
        <p className="mt-3 text-muted-foreground">{m.article_introuvable_texte()}</p>
        <Link
          to="/magazine"
          className="btn-fx mt-8 inline-flex rounded-full bg-primary px-6 py-3 font-bold text-primary-foreground"
        >
          {m.article_voir_tous()}
        </Link>
      </main>
      <SiteFooter />
    </div>
  );
}
