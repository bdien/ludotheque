import { Accordion, AccordionDetails, Divider, Fab, Paper, Stack, styled } from "@mui/material";
import MuiAccordionSummary, { type AccordionSummaryProps } from "@mui/material/AccordionSummary";
import Box from "@mui/material/Box";
import Icon from "@mui/material/Icon";
import { useTheme } from "@mui/material/styles";
import Typography from "@mui/material/Typography";
import useMediaQuery from "@mui/material/useMediaQuery";
import { useRef } from "react";
import ReactMarkdown from "react-markdown";
import { navigate } from "wouter/use-browser-location";
import type { BigItem } from "../api/generated";
import { useBigItem } from "../api/hooks";
import EmblaCarousel from "../components/EmblaCarousel";
import { ItemIdBox } from "../components/itemIdBox";
import { useGlobalStore } from "../hooks/global_store";

interface ItemProps {
  id: number;
}

/* ── Styled components ──────────────────────────────────────── */

const StyledAccordion = styled(Accordion)(({ theme }) => ({
  borderRadius: "16px !important",
  border: `1px solid ${theme.palette.divider}`,
  boxShadow: "none",
  "&::before": { display: "none" },
  marginBottom: theme.spacing(1.5),
  overflow: "hidden",
}));

const AccordionSummary = styled((props: AccordionSummaryProps) => (
  <MuiAccordionSummary {...props} />
))(({ theme }) => ({
  backgroundColor: theme.palette.background.paper,
  minHeight: 48,
  fontWeight: 600,
  "& .MuiAccordionSummary-content": {
    marginLeft: theme.spacing(0.5),
    alignItems: "center",
    gap: theme.spacing(1),
  },
}));

function displayPlayersText(item: BigItem) {
  let txt = item.players_min?.toString() ?? "";
  if (item.players_max === 99) txt += "+";
  else if (item.players_min !== item.players_max) txt += ` – ${item.players_max?.toString()}`;
  return txt;
}

/* ── Quick‑stat item for the metadata row ────────────────────── */
function QuickStat({ icon, value, label }: { icon: string; value: string; label: string }) {
  return (
    <Stack
      spacing={0.25}
      sx={{
        alignItems: "center",
        minWidth: 56,
      }}
    >
      <Icon sx={{ fontSize: "1.3rem", color: "primary.main" }}>{icon}</Icon>
      <Typography
        variant="body2"
        sx={{
          fontWeight: 700,
          lineHeight: 1,
        }}
      >
        {value}
      </Typography>
      <Typography
        variant="caption"
        sx={{
          color: "text.secondary",
          lineHeight: 1,
        }}
      >
        {label}
      </Typography>
    </Stack>
  );
}

/* ════════════════════════════════════════════════════════════════
   Main component
   ════════════════════════════════════════════════════════════ */
export function BigItemView(props: ItemProps) {
  const theme = useTheme();
  const desktop = useMediaQuery(theme.breakpoints.up("sm"));
  const { item, error } = useBigItem(props.id);
  const { account } = useGlobalStore();
  const descRef = useRef<HTMLDivElement>(null);

  if (error) return <div>Server error: {error.cause}</div>;
  if (!item) return;

  const pictures = item.pictures?.length ? item.pictures : ["../../notavailable.webp"];

  window.scrollTo(0, 0);

  /* ── Shared FAB style ─────────────────────────────────────── */
  const fabSx = {
    bgcolor: "rgba(255,255,255,0.82)",
    backdropFilter: "blur(8px)",
    boxShadow: "0 2px 8px rgba(0,0,0,0.12)",
    "&:hover": { bgcolor: "rgba(255,255,255,0.96)" },
  };

  // ── render ────────────────────────────────────────────────
  return (
    <Box sx={{ maxWidth: 900, mx: "auto", pb: 4, position: "relative" }}>
      {/* ── Floating actions (top‑right, page‑level) ─────── */}
      <Stack
        direction={desktop ? "row" : "column-reverse"}
        spacing={1}
        sx={{ position: "absolute", top: 8, right: 8, zIndex: 10 }}
      >
        {account?.rights.includes("item_manage") && (
          <Fab
            size="small"
            title="Editer"
            sx={fabSx}
            onClick={() => {
              window.umami?.track("FicheGrandJeu: Editer");
              navigate(`/bigitems/${item.id}/edit`);
            }}
          >
            <Icon>edit</Icon>
          </Fab>
        )}
        {navigator.share && (
          <Fab
            size="small"
            title="Partager"
            sx={fabSx}
            onClick={() => {
              window.umami?.track("FicheJeu: Partager");
              navigator
                .share({ url: window.location.href, title: item.name })
                .catch((e) => console.warn(e.message));
            }}
          >
            <Icon>share</Icon>
          </Fab>
        )}
      </Stack>

      {/* ── Image carousel ──────────────────────────────── */}
      <Box sx={{ height: "clamp(200px, 38vh, 480px)", mb: 2 }}>
        <EmblaCarousel
          slides={pictures.map((pic, _i) => (
            <Box
              component="img"
              className="embla__slide"
              sx={{
                objectFit: "contain",
                maxHeight: "100%",
                filter: "drop-shadow(3px 6px 8px rgba(0,0,0,0.18))",
              }}
              key={pic}
              src={`/storage/img/${pic}`}
            />
          ))}
        />
      </Box>

      {/* ── Main info card ─────────────────────────────────── */}
      <Paper
        elevation={0}
        sx={{
          borderRadius: "20px",
          border: `1px solid ${theme.palette.divider}`,
          overflow: "hidden",
          mb: 2,
        }}
      >
        {/* Title + Status */}
        <Box sx={{ px: { xs: 2, sm: 3 }, pt: { xs: 2, sm: 2.5 }, pb: 1 }}>
          <Stack
            direction="row"
            spacing={1}
            sx={{
              alignItems: "center",
              flexWrap: "nowrap",
            }}
          >
            <Typography
              variant={desktop ? "h4" : "h5"}
              sx={{
                fontWeight: 800,
                lineHeight: 1.2,
                letterSpacing: "-0.02em",
                color: "primary.dark",
              }}
            >
              {item.name}
            </Typography>
            <ItemIdBox item={item} />
          </Stack>
        </Box>

        {/* Quick stats strip */}
        <Divider />
        <Stack
          direction="row"
          sx={{
            justifyContent: "space-evenly",
            py: 1.5,
          }}
        >
          <QuickStat icon="people_alt" value={displayPlayersText(item)} label="joueurs" />
        </Stack>

        {/* Description */}
        {item.description && (
          <>
            <Divider />
            <Box
              sx={{
                px: { xs: 2, sm: 3 },
                pt: 2,
                pb: 0.5,
                position: "relative",
              }}
            >
              <Box ref={descRef}>
                <ReactMarkdown>{item.description}</ReactMarkdown>
              </Box>
            </Box>
          </>
        )}
      </Paper>

      {/* ── Notes ───────────────────────────────────────────── */}
      {item.notes && (
        <Paper
          elevation={0}
          sx={{
            mb: 2,
            px: 2,
            py: 1.5,
            borderRadius: "16px",
            bgcolor: "rgba(85,108,214,0.05)",
            border: "1px solid rgba(85,108,214,0.12)",
          }}
        >
          <Stack
            direction="row"
            spacing={1}
            sx={{
              alignItems: "flex-start",
            }}
          >
            <Icon sx={{ color: "primary.main", fontSize: "1.15rem", mt: "3px" }}>
              sticky_note_2
            </Icon>
            <Typography
              variant="body2"
              sx={{
                color: "text.secondary",
                lineHeight: 1.6,
              }}
            >
              {item.notes}
            </Typography>
          </Stack>
        </Paper>
      )}

      {/* ── Game contents ───────────────────────────────────── */}
      {item.content && item.content.length > 0 && (
        <StyledAccordion defaultExpanded>
          <AccordionSummary expandIcon={<Icon>expand_more</Icon>}>
            <Icon sx={{ color: "text.secondary", fontSize: "1.2rem" }}>inventory_2</Icon>
            <Typography
              variant="body2"
              sx={{
                fontWeight: 600,
              }}
            >
              Contenu du jeu
            </Typography>
          </AccordionSummary>
          <AccordionDetails sx={{ px: 2, py: 1.5 }}>
            <Box
              component="ul"
              sx={{
                m: 0,
                pl: 2.5,
                "& li": {
                  color: "text.secondary",
                  fontSize: "0.9rem",
                  py: 0.25,
                },
              }}
            >
              {item.content.map((row, idx) => (
                <li key={idx}>{row}</li>
              ))}
            </Box>
          </AccordionDetails>
        </StyledAccordion>
      )}
    </Box>
  );
}
