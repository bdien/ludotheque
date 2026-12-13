import { useAuth0 } from "@auth0/auth0-react";
import { Icon, Typography } from "@mui/material";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import { differenceInWeeks } from "date-fns";
import type { Item } from "../api/generated";
import { useItems } from "../api/hooks";
import { GameNights } from "../components/GameNights";
import ItemImage from "../components/ItemImage";
import { NextOpening } from "../components/NextOpening";
import { useGlobalStore } from "../hooks/global_store";
import { useOnlineStatus } from "../hooks/useOnlineStatus";

export function Main() {
  const { info, account } = useGlobalStore();
  const { isAuthenticated, user } = useAuth0();
  const { items } = useItems();
  const isOnline = useOnlineStatus();

  // Filtres les jeux récents
  let lastitems: Item[] = [];
  if (items) {
    lastitems = Array.from(items.values())
      .sort((a, b) => (a.created_at < b.created_at ? 0 : -1))
      .filter(
        (i) =>
          i.created_at && differenceInWeeks(new Date(), i.created_at) <= info.item_new && i.enabled,
      )
      .slice(0, 8);
  }

  return (
    <>
      {!isOnline && (
        <Alert severity="warning" icon={<Icon>wifi_off</Icon>} sx={{ mb: 2 }}>
          Vous êtes hors-ligne. Certaines fonctionnalités peuvent être limitées.
        </Alert>
      )}

      {isAuthenticated && account && !account?.id && (
        <Alert severity="error">
          Nous n'arrivons pas à trouver l'adhérent correspondant à votre email ({user?.email}).
          <br />
          Pourriez-vous <a href="mailto:laludodupoissonlune@gmail.com">nous contacter</a> afin de
          résoudre ce problème ?
        </Alert>
      )}

      {/* Prochaine ouverture */}
      <NextOpening nextopening={info.next_opening} />

      {/* Soirées jeux */}
      <GameNights />

      <Box sx={{ pb: 2, textAlign: "justify" }}>
        <p>
          La <b>Ludo du Poisson Lune</b> vous propose un espace jeux pour passer un bon moment en
          famille ou entre amis. La Ludo, c'est un choix de {info ? info.nbitems : "près de 1000"}{" "}
          jeux pour tout public (de 9 mois à 99 ans), pour jouer sur place ou à la maison.
        </p>

        <p>
          Nous sommes ouverts <b>tous les samedis de 10h30 à 12h</b>, sauf les samedis du milieu des
          vacances scolaires et jours fériés, au <b>pôle enfance de la Passerelle</b>,{" "}
          <a href="https://www.google.com/maps/place/48%C2%B008'04.6%22N+1%C2%B032'15.6%22W">
            à proximité du cinéma
          </a>{" "}
          à Acigné.
        </p>
        {info.planning_url && (
          <p>
            Si vous souhaitez aider aux permanences, n'hésitez pas à vous inscrire sur{" "}
            <a href="/planning">le planning</a>. Les emprunts sont gratuits votre jour de permanence
            !
          </p>
        )}
        <p>
          Vous pouvez nous contacter par e-mail à{" "}
          <a href="mailto:laludodupoissonlune@gmail.com">laludodupoissonlune@gmail.com</a>
        </p>

        {lastitems.length > 0 && (
          <Box
            sx={{
              backgroundColor: "white",
              px: 1,
              mb: 1,
              width: "100%",
              borderRadius: "8px",
            }}
          >
            <Typography
              variant="overline"
              sx={{
                fontSize: "1rem",
              }}
            >
              Dernières arrivées
            </Typography>
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                flexWrap: "wrap",
                pb: 1,
                width: "100%",
                gap: "2vw",
              }}
            >
              {lastitems.map((i) => (
                <div style={{ maxWidth: "21vw" }} key={i.id}>
                  <ItemImage id={i.id} />
                </div>
              ))}
            </Box>
          </Box>
        )}

        {info?.pricing && (
          <>
            <p>
              <b>Conditions:</b>
              <br />
            </p>
            <ul>
              <li>Adhésion annuelle familiale de {info.pricing.yearly}€ (Caution de 40€).</li>
              <li>{info.loan.maxitems} jeux max en même temps.</li>
              {info.summer_mode && (
                <li>Mode été 🌞: {info.pricing.regular_summer}€ / jeu pour l'été</li>
              )}
              <li>
                Un jeu: {info.pricing.regular}€ pour {info.loan.weeks} semaines
              </li>
              <li>
                Carte prépayée (Optionnelle): {info.pricing.card}€ (
                {info.pricing.card / info.pricing.regular} jeux +{" "}
                {(info.pricing.card_value - info.pricing.card) / info.pricing.regular} gratuits).
              </li>
              <li>
                Grands jeux:
                <ul>
                  <li>
                    {info.pricing_big.non_members}€ par jeu (Adhérents: {info.pricing_big.members}€)
                  </li>
                  <li>
                    Caution (non-encaissée):
                    <ul>
                      <li>1 Jeu: {info.pricing_big.deposit_single}€</li>
                      <li>
                        2 Jeux et plus: {info.pricing_big.deposit_base}€ +{" "}
                        {info.pricing_big.deposit_per_game}€/jeu
                      </li>
                    </ul>
                  </li>
                </ul>
              </li>
            </ul>
          </>
        )}
      </Box>

      <img
        src="/photomain.webp"
        alt="Logo"
        fetchPriority="high"
        style={{ maxWidth: "50vw", borderRadius: "2%" }}
      />
    </>
  );
}
