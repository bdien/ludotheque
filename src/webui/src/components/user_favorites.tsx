import { useAutoAnimate } from "@formkit/auto-animate/react";
import { Icon } from "@mui/material";
import Box from "@mui/material/Box";
import { mutate } from "swr";
import { unfavItem } from "../api/calls";
import { MiniItem } from "./mini_item";

interface UserFavoritesProps {
  userId: number;
  userFavorites: number[];
}

export function UserFavorites(props: UserFavoritesProps) {
  const [parent] = useAutoAnimate();

  if (props.userFavorites.length === 0)
    return (
      <Box sx={{ mx: "auto", textAlign: "center" }}>
        <Icon sx={{ color: "text.disabled", fontSize: "min(40vw, 250px)", mt: 4 }}>
          heart_broken
        </Icon>
        <br />
        Pas de favoris pour le moment
        <br />
        <Box sx={{ display: "inline-flex", alignItems: "center", p: 1 }}>
          Utilisez l'icone <Icon sx={{ mx: 0.5 }}>favorite</Icon> sur les jeux pour en ajouter.
        </Box>
      </Box>
    );

  return (
    <Box
      ref={parent}
      sx={{
        display: "flex",
        flexWrap: "wrap",
      }}
    >
      {props.userFavorites?.map((objid) => (
        <MiniItem
          key={objid}
          id={objid}
          display_status={true}
          action={{
            text: (
              <Box sx={{ display: "flex", textAlign: "center" }}>
                <Icon sx={{ mr: 0.5 }}>heart_broken</Icon>Enlever
              </Box>
            ),
            func: () => {
              unfavItem(objid).then(() => mutate(`/api/users/${props.userId}`));
            },
          }}
        />
      ))}
    </Box>
  );
}
