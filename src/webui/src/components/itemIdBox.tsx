import { Box, Typography, useTheme } from "@mui/material";
import useMediaQuery from "@mui/material/useMediaQuery";
import type { BigItem } from "../api/generated";
import type { ItemModel } from "../api/models";
import { ageColors } from "./age_chip";

export function ItemIdBox({ item }: { item: ItemModel | BigItem }) {
  const theme = useTheme();
  const desktop = useMediaQuery(theme.breakpoints.up("sm"));

  var bgcolor = "#cac0aa";
  var fgcolor = "#000000";
  if ("age" in item) {
    bgcolor = ageColors(item.age)[0];
    fgcolor = ageColors(item.age)[1];
  }

  return (
    <Box
      sx={{
        display: "inline-flex",
        alignItems: "center",
        justifyContent: "center",
        bgcolor: bgcolor,
        border: "1.5px solid rgba(0,0,0,0.12)",
        borderRadius: "10px",
        px: 0.5,
        py: 0.5,
        mr: 0.5,
        minWidth: 36,
        flexShrink: 0,
        boxShadow: "0 1px 3px rgba(0,0,0,0.1)",
      }}
    >
      <Typography
        sx={{
          fontWeight: 800,
          fontSize: desktop ? "1.1rem" : "0.95rem",
          color: fgcolor,
          lineHeight: 1,
        }}
      >
        {item.id}
      </Typography>
    </Box>
  );
}
