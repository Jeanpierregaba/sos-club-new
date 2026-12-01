import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { ArrowLeft, Sparkles } from "lucide-react";

import { BadgesParcours } from "@/components/certification/BadgesParcours";
import { Vies } from "@/components/quiz/Vies";
import { CarteCertificat } from "@/components/certification/CarteCertificat";
import { CartePlace } from "@/components/certification/CartePlace";
import { ServiceIndisponible } from "@/components/ServiceIndisponible";
import {
  chargerAcquisCertification,
  chargerMaCertification,
  ErreurApi,
  type AcquisCertification,
  type MaCertification,
} from "@/lib/api/client";
import { prochainBadge, quizRestants } from "@/lib/certification";

export const Route = createFileRoute("/_connecte/certification/parcours/")({
  gcTime: 0,
  beforeLoad: ({ context }) => {
    if (context.moi.role === "admin") throw redirect({ to: "/admin/certification" });
    // La certification est réservée aux élèves (spec 057) : un visiteur joue aux quiz.
    if (context.moi.role === "visiteur") throw redirect({ to: "/quiz" });
  },
  loader: async () => {
    try {
      return {
        parcours: await chargerMaCertification(),
        refus: null,
        acquis: null as AcquisCertification | null,
      };
    } catch (e) {
      // Un encadreur (spec 057), un élève sans club : l'API refuse, la page l'explique.
      if (e instanceof ErreurApi && e.statut === 403)
        return {
          parcours: null as MaCertification | null,
          refus: e.message,
          // Ses badges et son certificat restent à lui, même sans accès au parcours (spec 053).
          acquis: await chargerAcquisCertification(),
        };
      throw e;
    }
  },
  head: () => ({
    meta: [
      { title: "Ma certification — Club Santé SOS Docteur TV" },
      { name: "robots", content: "noindex" },
    ],
  }),
  errorComponent: ServiceIndisponible,
  component: MaCertificationPage,
});

function MaCertificationPage() {
  const { parcours, refus, acquis } = Route.useLoaderData();
  const encadreur = Route.useRouteContext().moi.role === "encadreur";
  const prochain = parcours ? prochainBadge(parcours.badges, parcours.reussies) : null;

  return (
    <main className="min-h-screen bg-carnet px-4 py-10 sm:px-6">
      <div className="mx-auto max-w-4xl space-y-8">
        <Link
          to="/mon-espace"
          className="inline-flex items-center gap-2 text-sm font-bold text-logo-blue hover:underline"
        >
          <ArrowLeft className="size-4" /> Mon espace
        </Link>
        <header>
          <p className="flex items-center gap-3 text-sm font-extrabold uppercase tracking-widest text-logo-red">
            <span className="h-1 w-8 rounded-full bg-primary" />
            Parcours officiel
          </p>
          <h1 className="mt-3 text-4xl leading-tight md:text-5xl">
            <span className="text-logo-blue">Ma certification</span>{" "}
            <span className="text-primary">Génie Imhotep</span>
          </h1>
          {parcours && (
            <p className="mt-3 max-w-2xl text-muted-foreground">
              {parcours.places.length} quiz à réussir dans l'ordre, en 5 groupes de 4, chacun avec{" "}
              {parcours.nb_questions} questions chronométrées et {parcours.seuil} bonnes réponses
              pour le valider : à la première erreur, le quiz recommence. Lis le fascicule avant de
              jouer : chaque groupe terminé débloque son badge, et les {parcours.places.length} quiz
              ton certificat.
            </p>
          )}
        </header>

        {refus && (
          <div className="rounded-3xl bg-card p-6 shadow-card">
            <p className="font-semibold">{refus}</p>
            {encadreur && (
              <>
                <p className="mt-2 text-muted-foreground">
                  Ton rôle : confirmer tes élèves dans Mon Club Santé, puis les encourager à se
                  certifier. Une fois ton compte vérifié, les quiz santé te restent ouverts pour
                  réviser.
                </p>
                <Link
                  to="/quiz"
                  className="btn-fx mt-4 inline-flex h-11 items-center rounded-full bg-primary px-5 text-sm font-bold text-primary-foreground"
                >
                  Jouer aux quiz
                </Link>
              </>
            )}
          </div>
        )}

        {acquis && acquis.badges.length > 0 && (
          <section
            aria-label="Tes badges obtenus"
            className="rounded-3xl bg-card p-5 shadow-card sm:p-8"
          >
            <BadgesParcours badges={acquis.badges} />
          </section>
        )}
        {acquis?.certificat && <CarteCertificat certificat={acquis.certificat} />}

        {parcours && (
          <>
            <section
              aria-label="Ta progression"
              className="rounded-3xl bg-card p-5 shadow-card sm:p-8"
            >
              <div className="flex flex-wrap items-end justify-between gap-3">
                <p className="font-display text-5xl text-logo-blue">
                  {parcours.reussies}
                  <span className="text-2xl text-muted-foreground">
                    {" "}
                    / {parcours.places.length} quiz réussis
                  </span>
                </p>
                {prochain && (
                  <p className="inline-flex items-center gap-2 rounded-full bg-sun/30 px-4 py-2 text-sm font-bold text-ink">
                    <Sparkles aria-hidden className="size-4" />
                    {prochain.manquent > 0
                      ? `Encore ${quizRestants(prochain.manquent)} pour le badge ${prochain.badge.nom}`
                      : `Badge ${prochain.badge.nom} en cours de délivrance`}
                  </p>
                )}
              </div>
              <div
                role="progressbar"
                aria-label="Quiz du parcours réussis"
                aria-valuemin={0}
                aria-valuemax={parcours.places.length}
                aria-valuenow={parcours.reussies}
                className="mt-4 h-3 overflow-hidden rounded-full bg-mist"
              >
                <div
                  className="h-full rounded-full bg-primary transition-[width]"
                  style={{ width: `${(parcours.reussies / parcours.places.length) * 100}%` }}
                />
              </div>
              <div className="mt-6">
                <BadgesParcours badges={parcours.badges} />
              </div>
            </section>

            {parcours.certificat && <CarteCertificat certificat={parcours.certificat} />}

            {parcours.vies && (
              <section className="rounded-3xl bg-card p-5 shadow-card sm:p-7">
                <Vies vies={parcours.vies} />
              </section>
            )}

            <section aria-labelledby="titre-quiz">
              <h2 id="titre-quiz" className="font-sans text-xl font-extrabold text-logo-blue">
                Les {parcours.places.length} quiz du parcours
              </h2>
              {/* Spec 034 : 5 groupes de 4 quiz, chacun titré par le badge qu'il délivre (spec 050). */}
              {[...new Set(parcours.places.map((p) => p.thematique))].map((t) => {
                const places = parcours.places.filter((p) => p.thematique === t);
                return (
                  <div key={t} className="mt-6">
                    <h3 className="font-sans text-base font-extrabold text-ink">
                      Badge {places[0]?.thematique_nom}
                    </h3>
                    <ol className="mt-3 space-y-3">
                      {places.map((p) => (
                        <CartePlace key={p.place} place={p} seuil={parcours.seuil} />
                      ))}
                    </ol>
                  </div>
                );
              })}
            </section>
          </>
        )}
      </div>
    </main>
  );
}
