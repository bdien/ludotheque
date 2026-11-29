import { Box, Button, Typography } from "@mui/material";
import { navigate } from "wouter/use-browser-location";

export function NotFound() {
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        height: "60vh",
        textAlign: "center",
        px: 2,
      }}
    >
      <Typography
        variant="h3"
        gutterBottom
        sx={{
          color: "text.secondary",
        }}
      >
        404
      </Typography>
      <Typography
        variant="h6"
        sx={{
          color: "text.secondary",
          mb: 2,
        }}
      >
        Page introuvable
      </Typography>
      <Button variant="contained" onClick={() => navigate("/")}>
        Accueil
      </Button>
    </Box>
  );
}
