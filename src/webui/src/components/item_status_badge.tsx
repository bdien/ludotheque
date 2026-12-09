import Icon from "@mui/material/Icon";
import Stack, { type StackProps } from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import type { Item } from "../api/generated";

export default function ItemStatusBadge({ item, sx = [] }: { item: Item; sx?: StackProps["sx"] }) {
  const available = item?.enabled && item?.status === "in";
  const color = available ? "success.main" : "text.secondary";
  const icon = available ? "check_circle" : "cancel";
  let label = available ? "Disponible" : "Indisponible";
  if (!item?.enabled) label = "Retiré";
  else if (item?.status === "out" && item?.return_date)
    label = `Retour le ${new Date(item.return_date).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" })}`;
  else if (item?.status === "out") label = "Emprunté";
  if (item?.free && available) label += " (Emprunt gratuit)";

  return (
    <Stack
      direction="row"
      spacing={0.5}
      sx={[{ alignItems: "center" }, ...(Array.isArray(sx) ? sx : [sx])]}
    >
      <Icon sx={{ fontSize: "1rem", color }}>{icon}</Icon>
      <Typography variant="body2" sx={{ fontWeight: 600, fontSize: "0.8rem", color }}>
        {label}
      </Typography>
    </Stack>
  );
}
